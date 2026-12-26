"""Lazy-cached NidaanKosha deterministic resolver & optional ML fallback service."""

from __future__ import annotations

import logging
import threading
from typing import Any, Literal

from app.core.config import Settings
from app.schemas.reports import MLMappingCandidateSchema, ObservationMappingMetadata
from app.services.clinical_engine_adapter import ensure_medipulse_on_path

logger = logging.getLogger("arogyaone.nidaankosha")

_LOCK = threading.Lock()
_CACHED_REPO: Any | None = None
_REPO_LOAD_FAILED: bool = False
_CACHED_ML_PREDICTOR: Any | None = None


def reset_nidaankosha_caches() -> None:
    """Clear cached repository and ML predictor (primarily for isolated tests)."""
    global _CACHED_REPO, _REPO_LOAD_FAILED, _CACHED_ML_PREDICTOR
    with _LOCK:
        _CACHED_REPO = None
        _REPO_LOAD_FAILED = False
        _CACHED_ML_PREDICTOR = None


def _get_mapping_repository() -> Any | None:
    global _CACHED_REPO, _REPO_LOAD_FAILED
    if _CACHED_REPO is not None:
        return _CACHED_REPO
    if _REPO_LOAD_FAILED:
        return None
    with _LOCK:
        if _CACHED_REPO is not None:
            return _CACHED_REPO
        if _REPO_LOAD_FAILED:
            return None
        try:
            ensure_medipulse_on_path()
            from clinical_engine.data_access.nidaankosha.normalization.mapping_repository import (  # noqa: E402
                NidaanKoshaMappingRepository,
            )

            _CACHED_REPO = NidaanKoshaMappingRepository()
            return _CACHED_REPO
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            _REPO_LOAD_FAILED = True
            logger.warning("NidaanKosha mapping catalog unavailable: %s", type(exc).__name__)
            return None


def _get_ml_predictor(settings: Settings) -> Any | None:
    """Lazily initialize ML predictor ONLY when the feature flag is enabled."""
    global _CACHED_ML_PREDICTOR
    if not settings.medipulse_ml_candidate_ranking_enabled:
        return None
    if _CACHED_ML_PREDICTOR is not None:
        return _CACHED_ML_PREDICTOR
    with _LOCK:
        if _CACHED_ML_PREDICTOR is not None:
            return _CACHED_ML_PREDICTOR
        ensure_medipulse_on_path()
        from clinical_engine.data_access.nidaankosha.normalization.ml_candidate_predictor import (  # noqa: E402
            NidaanKoshaMLCandidatePredictor,
        )

        _CACHED_ML_PREDICTOR = NidaanKoshaMLCandidatePredictor()
        return _CACHED_ML_PREDICTOR


def get_nidaankosha_resolver(settings: Settings) -> Any | None:
    """Return a resolver wired with cached catalog repo and flag-gated ML predictor."""
    repo = _get_mapping_repository()
    if repo is None:
        return None
    ensure_medipulse_on_path()
    from clinical_engine.data_access.nidaankosha.normalization.mapping_resolver import (  # noqa: E402
        NidaanKoshaMappingResolver,
    )

    ml_enabled = bool(settings.medipulse_ml_candidate_ranking_enabled)
    ml_predictor = _get_ml_predictor(settings) if ml_enabled else None
    return NidaanKoshaMappingResolver(
        repo,
        ml_predictor=ml_predictor,
        ml_candidate_ranking_enabled=ml_enabled,
    )


def build_mapping_metadata(res: Any) -> ObservationMappingMetadata:
    """
    Convert a MappingResolutionResult into safe, backward-compatible API metadata.
    Never exposes NidaanKosha document_id and never promotes dataset/ML candidates
    to externally verified mappings.
    """
    dataset_status = (
        res.mapping_status.value
        if hasattr(res.mapping_status, "value")
        else str(res.mapping_status)
    )
    ml_cands: list[MLMappingCandidateSchema] = [
        MLMappingCandidateSchema(
            candidate_loinc=str(c["candidate_loinc"]),
            rank=int(c["rank"]),
            score=float(c["score"]),
            score_type=str(c["score_type"]),
            calibration_status=str(c["calibration_status"]),
            requires_external_verification=True,
        )
        for c in (getattr(res, "ml_candidates", None) or [])[:3]
    ]

    ml_status = getattr(res, "ml_status", None)
    dataset_selected = getattr(res, "selected_loinc", None)
    is_verified = bool(getattr(res, "external_terminology_verified", False))

    if is_verified and dataset_selected:
        mapping_source: Literal[
            "DATASET_MAPPING_CANDIDATE",
            "ML_CANDIDATE",
            "EXTERNALLY_VERIFIED_MAPPING",
            "UNRESOLVED",
        ] = "EXTERNALLY_VERIFIED_MAPPING"
        api_status = "EXTERNALLY_VERIFIED_MAPPING"
        selected_loinc = str(dataset_selected)
        candidate_loinc = str(dataset_selected)
        requires_ext = False
    elif dataset_selected:
        # Dataset-derived evidence only; NOT externally verified.
        mapping_source = "DATASET_MAPPING_CANDIDATE"
        api_status = dataset_status
        selected_loinc = None
        candidate_loinc = str(dataset_selected)
        requires_ext = True
    elif ml_cands:
        mapping_source = "ML_CANDIDATE"
        api_status = ml_status or "ML_CANDIDATE"
        selected_loinc = None
        candidate_loinc = None
        requires_ext = True
    else:
        mapping_source = "UNRESOLVED"
        # Keep deterministic mapping_status strictly separate from ml_status
        api_status = dataset_status
        selected_loinc = None
        candidate_loinc = None
        requires_ext = True

    return ObservationMappingMetadata(
        mapping_status=api_status,
        mapping_source=mapping_source,
        dataset_mapping_status=dataset_status,
        normalized_label=getattr(res, "normalized_label", None),
        lexical_unit=getattr(res, "lexical_unit", None),
        candidate_loinc=candidate_loinc,
        selected_loinc=selected_loinc,
        ml_status=ml_status,
        ml_candidates=ml_cands,
        external_terminology_verified=is_verified,
        requires_external_verification=requires_ext,
        resolution_reason=getattr(res, "resolution_reason", None),
    )

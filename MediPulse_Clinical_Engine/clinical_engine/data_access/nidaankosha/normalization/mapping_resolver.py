"""NidaanKosha evidence-based mapping resolver integrating with MediPulse normalization."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from clinical_engine.data_access.nidaankosha.normalization.mapping_repository import (
    NidaanKoshaMappingRepository,
)
from clinical_engine.data_access.nidaankosha.normalization.mapping_scorer import (
    MappingStatus,
    is_valid_loinc_format,
)
from clinical_engine.data_access.nidaankosha.normalization.ml_candidate_predictor import (
    NidaanKoshaMLCandidatePredictor,
)
from clinical_engine.data_access.nidaankosha.normalization.text_normalizer import (
    normalize_test_name,
)
from clinical_engine.pipeline.normalizer import UnitLexicalNormalizer


@dataclass(frozen=True)
class MappingResolutionResult:
    """Explainable resolution output preserving original labels, units, and all candidates."""

    original_label: str
    normalized_label: str
    original_loinc: Optional[str]
    original_unit: Optional[str]
    lexical_unit: Optional[str]
    unit_lexical_error: Optional[str]
    mapping_status: MappingStatus
    selected_loinc: Optional[str]
    confidence_score: float
    candidates: List[Dict[str, Any]] = field(default_factory=list)
    resolution_reason: str = ""
    external_terminology_verified: bool = False
    ml_candidates: List[Dict[str, Any]] = field(default_factory=list)
    ml_status: Optional[str] = None
    resolution_source: str = "DETERMINISTIC"
    requires_external_verification: bool = True


class NidaanKoshaMappingResolver:
    """
    Resolves test names and units against NidaanKosha dataset evidence.
    Never overwrites original labels/units, never accepts ambiguous/conflicting
    mappings silently, and never treats display_ranges as clinical reference intervals.
    Optional ML fallback runs ONLY for UNMAPPED labels when explicitly enabled.
    """

    def __init__(
        self,
        mapping_repository: NidaanKoshaMappingRepository,
        *,
        ml_predictor: Optional[NidaanKoshaMLCandidatePredictor] = None,
        ml_candidate_ranking_enabled: bool = False,
    ) -> None:
        self._repo = mapping_repository
        self._ml_predictor = ml_predictor
        self._ml_enabled = ml_candidate_ranking_enabled

    def resolve(
        self,
        raw_label: str,
        *,
        source_loinc: Optional[str] = None,
        raw_unit: Optional[str] = None,
    ) -> MappingResolutionResult:
        norm_label = normalize_test_name(raw_label)
        lex_unit, unit_err = UnitLexicalNormalizer.normalize_unit(raw_unit)

        if source_loinc and source_loinc.strip():
            loinc_clean = source_loinc.strip()
            if not is_valid_loinc_format(loinc_clean):
                return MappingResolutionResult(
                    original_label=raw_label,
                    normalized_label=norm_label,
                    original_loinc=source_loinc,
                    original_unit=raw_unit,
                    lexical_unit=lex_unit,
                    unit_lexical_error=unit_err,
                    mapping_status=MappingStatus.UNVERIFIED_MAPPING,
                    selected_loinc=None,
                    confidence_score=0.0,
                    candidates=[],
                    resolution_reason=f"Source LOINC '{loinc_clean}' has invalid format; kept unresolved.",
                )

        candidates = self._repo.lookup_candidates_by_test_name(raw_label)
        if not candidates:
            ml_cands: List[Dict[str, Any]] = []
            ml_status: Optional[str] = None
            res_source = "DETERMINISTIC"
            reason = f"No NidaanKosha mapping evidence found for '{raw_label}'."

            if self._ml_enabled and self._ml_predictor is not None:
                ml_res = self._ml_predictor.predict(raw_label, top_k=3)
                ml_status = ml_res.status
                ml_cands = [c.to_dict() for c in ml_res.candidates]
                res_source = "ML_FALLBACK"
                reason = (
                    f"No deterministic mapping found for '{raw_label}'; "
                    f"ML fallback returned status={ml_res.status} ({len(ml_cands)} candidates). "
                    "External terminology verification is required."
                )

            return MappingResolutionResult(
                original_label=raw_label,
                normalized_label=norm_label,
                original_loinc=source_loinc,
                original_unit=raw_unit,
                lexical_unit=lex_unit,
                unit_lexical_error=unit_err,
                mapping_status=MappingStatus.UNMAPPED,
                selected_loinc=None,
                confidence_score=0.0,
                candidates=[],
                resolution_reason=reason,
                ml_candidates=ml_cands,
                ml_status=ml_status,
                resolution_source=res_source,
                requires_external_verification=True,
            )

        # Filter to candidates with non-empty LOINC if any exist
        loinc_candidates = [c for c in candidates if c.get("candidate_loinc")]
        if not loinc_candidates:
            return MappingResolutionResult(
                original_label=raw_label,
                normalized_label=norm_label,
                original_loinc=source_loinc,
                original_unit=raw_unit,
                lexical_unit=lex_unit,
                unit_lexical_error=unit_err,
                mapping_status=MappingStatus.UNMAPPED,
                selected_loinc=None,
                confidence_score=0.0,
                candidates=candidates,
                resolution_reason=f"Test name '{raw_label}' observed in NidaanKosha without any LOINC code.",
            )

        top = loinc_candidates[0]
        top_status = MappingStatus(top["mapping_status"])
        top_conf = float(top["confidence_score"])

        # Only EXACT_OBSERVED_MAPPING or HIGH_CONSISTENCY_CANDIDATE yield a candidate LOINC;
        # AMBIGUOUS / CONFLICTING / UNVERIFIED remain unselected (selected_loinc=None).
        if top_status in (
            MappingStatus.EXACT_OBSERVED_MAPPING,
            MappingStatus.HIGH_CONSISTENCY_CANDIDATE,
        ):
            selected = str(top["candidate_loinc"])
            reason = str(top["rationale"])
        else:
            selected = None
            reason = (
                f"Candidate LOINC not auto-selected due to status {top_status.value}: "
                f"{top['rationale']}"
            )

        return MappingResolutionResult(
            original_label=raw_label,
            normalized_label=norm_label,
            original_loinc=source_loinc,
            original_unit=raw_unit,
            lexical_unit=lex_unit,
            unit_lexical_error=unit_err,
            mapping_status=top_status,
            selected_loinc=selected,
            confidence_score=top_conf,
            candidates=candidates,
            resolution_reason=reason,
            external_terminology_verified=bool(top.get("external_terminology_verified", False)),
        )

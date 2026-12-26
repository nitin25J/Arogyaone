"""Phase 6 tests for feature-flagged ML candidate-ranking integration."""

from __future__ import annotations

from pathlib import Path
import sys

import polars as pl

MEDIPULSE_ROOT = Path(__file__).resolve().parents[1]
if str(MEDIPULSE_ROOT) not in sys.path:
    sys.path.insert(0, str(MEDIPULSE_ROOT))

from clinical_engine.data_access.nidaankosha.normalization import (  # noqa: E402  # pyright: ignore[reportMissingImports]
    MappingStatus,
    NidaanKoshaMLCandidatePredictor,
    NidaanKoshaMappingRepository,
    NidaanKoshaMappingResolver,
)
from app.core.config import Settings  # noqa: E402  # pyright: ignore[reportMissingImports]
from app.schemas.reports import PageExtractionResult, ParsedObservation  # noqa: E402  # pyright: ignore[reportMissingImports]
from app.services.clinical_engine_adapter import MediPulseClinicalAdapter  # noqa: E402  # pyright: ignore[reportMissingImports]


def test_default_feature_flag_is_false() -> None:
    s = Settings(_env_file=None)
    assert s.medipulse_ml_candidate_ranking_enabled is False


def test_missing_and_corrupt_model_artifact_handled_safely(tmp_path: Path) -> None:
    missing = NidaanKoshaMLCandidatePredictor(model_path=tmp_path / "does_not_exist.joblib")
    assert missing.is_available is False
    res_missing = missing.predict("Haemoglobin")
    assert res_missing.status == "MODEL_UNAVAILABLE"
    assert res_missing.requires_external_verification is True
    assert res_missing.candidates == []

    bad_path = tmp_path / "corrupt.joblib"
    bad_path.write_bytes(b"corrupt joblib payload")
    corrupt = NidaanKoshaMLCandidatePredictor(model_path=bad_path)
    assert corrupt.is_available is False
    assert corrupt.predict("Haemoglobin").status == "MODEL_UNAVAILABLE"


def test_real_predictor_uncalibrated_topk_and_batch() -> None:
    predictor = NidaanKoshaMLCandidatePredictor()
    assert predictor.is_available is True

    batch = predictor.predict_batch(["Haemoglobin", "S. Creatinine", "   "], top_k=3)
    assert len(batch) == 3

    hb = batch[0]
    assert hb.original_test_name == "Haemoglobin"
    assert hb.model_version == "linearsvc-v1"
    assert hb.calibration_status == "UNCALIBRATED_DECISION_SCORE"
    assert hb.requires_external_verification is True
    assert len(hb.candidates) == 3
    assert hb.candidates[0].rank == 1
    assert hb.candidates[0].score_type == "linear_svc_decision_score"
    assert hb.candidates[0].requires_external_verification is True
    assert "not probabilities" in hb.disclaimer.lower()

    assert batch[2].status == "UNRESOLVED"
    assert batch[2].candidates == []


def test_resolver_deterministic_priority_feature_flag_and_ml_fallback(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir(parents=True)

    docs = [f"d{i}" for i in range(30)]
    df0 = pl.DataFrame(
        {
            "document_id": docs + ["a1", "a2", "a3", "a4"],
            "age": pl.Series([35] * 34, dtype=pl.Int64),
            "gender": ["male"] * 34,
            "test_name": ["Hemoglobin"] * 30 + ["Ambig Marker"] * 4,
            "display_ranges": ["13.0-17.0"] * 34,
            "value": ["14.2"] * 34,
            "unit": ["g/dL"] * 30 + ["mg/dL"] * 4,
            "specimen": ["blood"] * 34,
            "loinc": ["718-7"] * 30 + ["1111-1", "1111-1", "2222-2", "2222-2"],
        }
    )
    df0.write_parquet(raw / "0000.parquet")
    df0.head(1).write_parquet(raw / "0001.parquet")

    repo = NidaanKoshaMappingRepository(dataset_dir=tmp_path)
    repo.build_all_catalogs()
    predictor = NidaanKoshaMLCandidatePredictor()

    # Flag disabled -> ML never runs
    resolver_off = NidaanKoshaMappingResolver(
        repo, ml_predictor=predictor, ml_candidate_ranking_enabled=False
    )
    res_off = resolver_off.resolve("Haemoglobin Unseen Variant", raw_unit="g/dL")
    assert res_off.mapping_status == MappingStatus.UNMAPPED
    assert res_off.resolution_source == "DETERMINISTIC"
    assert res_off.ml_candidates == []

    # Flag enabled -> deterministic match takes priority; ambiguous never overridden by ML
    resolver_on = NidaanKoshaMappingResolver(
        repo, ml_predictor=predictor, ml_candidate_ranking_enabled=True
    )
    res_det = resolver_on.resolve("Hemoglobin", raw_unit="g/dL")
    assert res_det.mapping_status == MappingStatus.EXACT_OBSERVED_MAPPING
    assert res_det.selected_loinc == "718-7"
    assert res_det.resolution_source == "DETERMINISTIC"
    assert res_det.ml_candidates == []

    res_ambig = resolver_on.resolve("Ambig Marker", raw_unit="mg/dL")
    assert res_ambig.mapping_status == MappingStatus.AMBIGUOUS_MAPPING
    assert res_ambig.selected_loinc is None
    assert res_ambig.resolution_source == "DETERMINISTIC"
    assert res_ambig.ml_candidates == []

    # Invalid source LOINC stays unverified and does not auto-select
    res_bad = resolver_on.resolve("Haemoglobin Unseen Variant", source_loinc="BAD_LOINC")
    assert res_bad.mapping_status == MappingStatus.UNVERIFIED_MAPPING
    assert res_bad.selected_loinc is None

    # Unseen name with flag enabled -> ML fallback populates top-3 candidates, selected_loinc stays None
    res_ml = resolver_on.resolve("Haemoglobin Unseen Variant", raw_unit="g/dL")
    assert res_ml.mapping_status == MappingStatus.UNMAPPED
    assert res_ml.resolution_source == "ML_FALLBACK"
    assert res_ml.selected_loinc is None
    assert len(res_ml.ml_candidates) == 3
    assert res_ml.requires_external_verification is True
    assert all(c["requires_external_verification"] is True for c in res_ml.ml_candidates)


def test_ml_never_triggers_clinical_evaluation() -> None:
    adapter = MediPulseClinicalAdapter()
    pages = [
        PageExtractionResult(
            page_number=1,
            extraction_method="embedded_text",
            text="Haemoglobin 14.2 g/dL",
            char_count=21,
            average_confidence=1.0,
        )
    ]
    obs = [
        ParsedObservation(
            raw_label="Haemoglobin",
            raw_value="14.2",
            numeric_value=14.2,
            value_status="valid",
            raw_unit="g/dL",
            canonical_unit=None,
            unit_status="unknown",
            page_number=1,
            source_line="Haemoglobin 14.2 g/dL",
            confidence=1.0,
            is_known_biomarker=False,
        )
    ]
    evaluated, _unresolved, _inc, summary = adapter.evaluate_observations(obs, pages)
    assert evaluated[0].clinical_evaluation_status == "CLINICAL_DATA_UNAVAILABLE"
    assert evaluated[0].is_abnormal is None
    assert evaluated[0].is_critical is False
    assert summary.evaluated_count == 0

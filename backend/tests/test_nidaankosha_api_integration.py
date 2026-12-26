"""Actual HTTP API integration tests for NidaanKosha resolver & optional ML fallback."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
import sys
from typing import Any

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
import pytest

from app.core.config import Settings, get_settings
from app.main import create_app
from app.services import nidaankosha_service


def _make_text_png(lines: list[str]) -> bytes:
    """Create a crisp synthetic PNG containing test-only report lines."""
    img = Image.new("RGB", (1000, 120 + 60 * len(lines)), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except Exception:
        font = ImageFont.load_default()
    y = 40
    for line in lines:
        draw.text((40, y), line, fill=(0, 0, 0), font=font)
        y += 55
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_client(*, ml_enabled: bool) -> TestClient:
    app = create_app()
    test_settings = Settings(
        medipulse_ml_candidate_ranking_enabled=ml_enabled,
        rate_limit_enabled=False,
    )
    app.dependency_overrides[get_settings] = lambda: test_settings
    return TestClient(app)


def _post_report(client: TestClient, png_bytes: bytes) -> dict[str, Any]:
    resp = client.post(
        "/api/v1/reports/extract",
        files={"file": ("synthetic_report.png", png_bytes, "image/png")},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _find_eval(payload: dict[str, Any], label_substring: str) -> dict[str, Any]:
    target = label_substring.lower()
    for item in payload["clinical_evaluations"]:
        if target in item["original_label"].lower():
            return item
    raise AssertionError(
        f"Observation containing '{label_substring}' not found. "
        f"Got: {[e['original_label'] for e in payload['clinical_evaluations']]}"
    )


def test_scenario_a_deterministic_mapping_via_http_api() -> None:
    nidaankosha_service.reset_nidaankosha_caches()
    client = _make_client(ml_enabled=False)
    png = _make_text_png(["ALKALINE PHOSPHATASE: 95 U/L (44 - 147)"])
    payload = _post_report(client, png)

    ev = _find_eval(payload, "alkaline phosphatase")
    assert ev["clinical_evaluation_status"] == "CLINICAL_DATA_UNAVAILABLE"
    assert ev["mapping"] is not None
    assert ev["mapping"]["mapping_status"] == "EXACT_OBSERVED_MAPPING"
    assert ev["mapping"]["mapping_source"] == "DATASET_MAPPING_CANDIDATE"
    assert ev["mapping"]["candidate_loinc"] == "6768-6"
    assert ev["mapping"]["selected_loinc"] is None
    assert ev["mapping"]["external_terminology_verified"] is False
    assert ev["mapping"]["requires_external_verification"] is True
    assert ev["mapping"]["ml_candidates"] == []
    assert nidaankosha_service._CACHED_ML_PREDICTOR is None


def test_scenario_b_ml_disabled_on_unmapped_label() -> None:
    nidaankosha_service.reset_nidaankosha_caches()
    client = _make_client(ml_enabled=False)
    png = _make_text_png(["Haemoglobin Unseen Variant ZZ99: 13.5 g/dL"])
    payload = _post_report(client, png)

    ev = _find_eval(payload, "zz99")
    assert ev["mapping"] is not None
    assert ev["mapping"]["mapping_status"] == "UNMAPPED"
    assert ev["mapping"]["mapping_source"] == "UNRESOLVED"
    assert ev["mapping"]["candidate_loinc"] is None
    assert ev["mapping"]["selected_loinc"] is None
    assert ev["mapping"]["ml_candidates"] == []
    assert nidaankosha_service._CACHED_ML_PREDICTOR is None


def test_scenario_c_ml_enabled_on_unmapped_label() -> None:
    nidaankosha_service.reset_nidaankosha_caches()
    client = _make_client(ml_enabled=True)
    png = _make_text_png(["Haemoglobin Unseen Variant ZZ99: 13.5 g/dL"])
    payload = _post_report(client, png)

    ev = _find_eval(payload, "zz99")
    assert ev["clinical_evaluation_status"] == "CLINICAL_DATA_UNAVAILABLE"
    assert ev["mapping"] is not None
    assert ev["mapping"]["mapping_source"] == "ML_CANDIDATE"
    assert ev["mapping"]["selected_loinc"] is None
    assert ev["mapping"]["candidate_loinc"] is None
    assert ev["mapping"]["external_terminology_verified"] is False
    assert ev["mapping"]["requires_external_verification"] is True
    ml_cands = ev["mapping"]["ml_candidates"]
    assert 1 <= len(ml_cands) <= 3
    for cand in ml_cands:
        assert cand["requires_external_verification"] is True
        assert cand["score_type"] == "linear_svc_decision_score"
        assert cand["calibration_status"] == "UNCALIBRATED_DECISION_SCORE"


def test_scenarios_d_and_e_ambiguous_and_conflicting_never_auto_selected_or_ml() -> None:
    nidaankosha_service.reset_nidaankosha_caches()
    client = _make_client(ml_enabled=True)
    png = _make_text_png(
        [
            "CALCIUM: 9.2 mg/dL",
            "MONOCYTES: 6.0 %",
        ]
    )
    payload = _post_report(client, png)

    calc = _find_eval(payload, "calcium")
    assert calc["mapping"]["mapping_status"] == "AMBIGUOUS_MAPPING"
    assert calc["mapping"]["selected_loinc"] is None
    assert calc["mapping"]["candidate_loinc"] is None
    assert calc["mapping"]["ml_candidates"] == []

    mono = _find_eval(payload, "monocytes")
    assert mono["mapping"]["mapping_status"] == "CONFLICTING_MAPPING"
    assert mono["mapping"]["selected_loinc"] is None
    assert mono["mapping"]["candidate_loinc"] is None
    assert mono["mapping"]["ml_candidates"] == []


def test_scenario_f_missing_model_artifact_handled_safely(tmp_path: Path) -> None:
    nidaankosha_service.reset_nidaankosha_caches()
    from clinical_engine.data_access.nidaankosha.normalization.ml_candidate_predictor import (
        NidaanKoshaMLCandidatePredictor,
    )

    missing_predictor = NidaanKoshaMLCandidatePredictor(model_path=tmp_path / "missing.joblib")
    assert missing_predictor.is_available is False
    nidaankosha_service._CACHED_ML_PREDICTOR = missing_predictor

    client = _make_client(ml_enabled=True)
    png = _make_text_png(["Haemoglobin Unseen Variant ZZ99: 13.5 g/dL"])
    payload = _post_report(client, png)

    ev = _find_eval(payload, "zz99")
    assert ev["clinical_evaluation_status"] == "CLINICAL_DATA_UNAVAILABLE"
    assert ev["mapping"]["mapping_status"] == "UNMAPPED"
    assert ev["mapping"]["ml_status"] == "MODEL_UNAVAILABLE"
    assert ev["mapping"]["ml_candidates"] == []
    assert ev["mapping"]["selected_loinc"] is None


def test_scenarios_g_and_h_clinical_safety_and_no_document_id_leakage() -> None:
    nidaankosha_service.reset_nidaankosha_caches()
    client = _make_client(ml_enabled=True)
    png = _make_text_png(
        [
            "ALKALINE PHOSPHATASE: 95 U/L",
            "Haemoglobin Unseen Variant ZZ99: 13.5 g/dL",
        ]
    )
    payload = _post_report(client, png)
    raw_text = str(payload).lower()
    assert "document_id" not in raw_text
    assert "health_score" not in raw_text
    for ev in payload["clinical_evaluations"]:
        assert ev["clinical_evaluation_status"] == "CLINICAL_DATA_UNAVAILABLE"
        assert ev["mapping"]["external_terminology_verified"] is False
        assert ev["mapping"]["requires_external_verification"] is True

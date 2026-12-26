"""Tests verifying static clinical data removal, CLINICAL_DATA_UNAVAILABLE, and preserved algorithms."""

from __future__ import annotations

from io import BytesIO
import logging
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
import pytest

from app.main import app
from app.schemas.reports import PageExtractionResult, ParsedObservation
from app.services.clinical_engine_adapter import MediPulseClinicalAdapter


client = TestClient(app)


def _build_digital_pdf(lines: list[str]) -> bytes:
    content_lines = ["BT", "/F1 12 Tf", "50 740 Td", "18 TL"]
    for idx, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        content_lines.append(f"({escaped}) Tj" if idx == 0 else f"T* ({escaped}) Tj")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [4 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        b"4 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents 5 0 R >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream\nendobj\n",
    ]
    buf = BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return buf.getvalue()


def _build_scanned_pdf(lines: list[str]) -> bytes:
    img = Image.new("RGB", (1100, 420), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
    y = 40
    for line in lines:
        draw.text((40, y), line, fill=(0, 0, 0), font=font)
        y += 55
    buf = BytesIO()
    img.save(buf, format="PDF")
    return buf.getvalue()


def test_static_clinical_datasets_are_decommissioned() -> None:
    """Confirm static clinical SQLite DB and reference JSONs are removed."""
    mp_root = Path(__file__).resolve().parents[2] / "MediPulse_Clinical_Engine"
    assert not (mp_root / "data" / "clinical_knowledge.db").exists()
    assert not (mp_root / "data" / "canonical_clinical_dataset.json").exists()
    assert not (mp_root / "data" / "canonical_clinical_dataset.py").exists()
    ref_dir = mp_root / "datasets" / "reference_data"
    assert list(ref_dir.glob("*.json")) == []


def test_adapter_returns_explicit_clinical_data_unavailable_without_db() -> None:
    """Without configured external providers, adapter preserves raw data and never fabricates."""
    adapter = MediPulseClinicalAdapter()
    pages = [
        PageExtractionResult(
            page_number=1,
            extraction_method="embedded_text",
            text="Hemoglobin: 4.5 g/dL 12.0 - 17.5",
            char_count=32,
            average_confidence=1.0,
        )
    ]
    obs = [
        ParsedObservation(
            raw_label="Hemoglobin",
            raw_value="4.5",
            numeric_value=4.5,
            value_status="valid",
            raw_unit="g/dL",
            canonical_unit=None,
            unit_status="unknown",
            reference_range="12.0 - 17.5",
            flag="low",
            page_number=1,
            source_line="Hemoglobin: 4.5 g/dL 12.0 - 17.5",
            confidence=1.0,
            is_known_biomarker=False,
        )
    ]
    evaluated, unresolved, inconclusive, summary = adapter.evaluate_observations(obs, pages)
    assert len(evaluated) == 1
    assert len(unresolved) == 1
    assert len(inconclusive) == 0
    item = evaluated[0]
    assert item.clinical_evaluation_status == "CLINICAL_DATA_UNAVAILABLE"
    assert item.is_abnormal is None
    assert item.is_critical is False
    assert item.medipulse_reference_range is None
    assert item.original_value == "4.5"
    assert item.original_unit == "g/dL"
    assert item.original_reference_range == "12.0 - 17.5"
    assert summary.evaluated_count == 0
    assert summary.unresolved_count == 1


def test_end_to_end_api_works_without_sqlite_and_preserves_safety(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Digital & scanned PDF uploads succeed with OCR + generic parsing and zero static fallback."""
    caplog.set_level(logging.INFO)
    before_files = set(Path(".").rglob("*"))

    pdf_bytes = _build_digital_pdf([
        "Arogyaone Lab Report",
        "Date: 2026-12-20",
        "Hemoglobin: 14.2 g/dL 12.0 - 17.5",
        "Unrecognized Test Name: 45 mg/dL 10 - 50",
    ])
    resp = client.post(
        "/api/v1/reports/extract",
        files={"file": ("report.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 200
    body = resp.json()

    assert body["status"] == "EXTRACTION_SUCCESS"
    assert len(body["observations"]) == 2
    assert len(body["clinical_evaluations"]) == 2
    assert body["clinical_summary"]["evaluated_count"] == 0
    assert body["clinical_summary"]["unresolved_count"] == 2
    assert body["clinical_evaluations"][0]["clinical_evaluation_status"] == "CLINICAL_DATA_UNAVAILABLE"
    assert body["clinical_evaluations"][0]["original_reference_range"] == "12.0 - 17.5"
    assert body["clinical_evaluations"][1]["original_label"] == "Unrecognized Test Name"

    serialized = str(body).lower()
    assert "health_score" not in serialized
    assert "diagnosed with" not in serialized

    assert "14.2" not in caplog.text
    assert "Hemoglobin" not in caplog.text

    scanned_bytes = _build_scanned_pdf(["Hemoglobin 14.1 g/dL", "Platelets 240 10^3/uL"])
    scanned_resp = client.post(
        "/api/v1/reports/extract",
        files={"file": ("scanned.pdf", scanned_bytes, "application/pdf")},
    )
    assert scanned_resp.status_code == 200
    assert scanned_resp.json()["pages"][0]["extraction_method"] == "ocr"
    assert scanned_resp.json()["clinical_evaluations"][0]["clinical_evaluation_status"] == "CLINICAL_DATA_UNAVAILABLE"

    after_files = set(Path(".").rglob("*"))
    new_files = {p for p in (after_files - before_files) if "__pycache__" not in str(p) and ".pytest_cache" not in str(p)}
    assert not new_files

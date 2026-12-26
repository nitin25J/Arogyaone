"""Real Phase 1 integration tests for POST /api/v1/reports/extract."""

from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import pypdfium2 as pdfium

from app.core.config import Settings, get_settings
from app.main import app, create_app


client = TestClient(app)


def _build_digital_pdf(pages_lines: list[list[str]]) -> bytes:
    """Generate a valid digital PDF with embedded Helvetica text using minimal PDF syntax."""
    objects: list[bytes] = []

    # 1: Catalog, 2: Pages
    page_obj_nums: list[int] = []
    font_obj_num = 3
    next_obj = 4

    page_entries: list[tuple[int, bytes]] = []
    for lines in pages_lines:
        content_lines = ["BT", "/F1 12 Tf", "50 740 Td", "18 TL"]
        for idx, line in enumerate(lines):
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            if idx == 0:
                content_lines.append(f"({escaped}) Tj")
            else:
                content_lines.append(f"T* ({escaped}) Tj")
        content_lines.append("ET")
        stream = "\n".join(content_lines).encode("latin-1")
        page_num = next_obj
        content_num = next_obj + 1
        next_obj += 2
        page_obj_nums.append(page_num)
        page_entries.append((page_num, stream))

    kids_str = " ".join(f"{n} 0 R" for n in page_obj_nums)
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(page_obj_nums)} >>\nendobj\n".encode("ascii"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    for page_num, stream in page_entries:
        content_num = page_num + 1
        objects.append(
            f"{page_num} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_obj_num} 0 R >> >> /Contents {content_num} 0 R >>\nendobj\n".encode("ascii")
        )
        objects.append(
            f"{content_num} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream\nendobj\n"
        )

    buf = BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


def _render_text_image(lines: list[str], *, size: tuple[int, int] = (1000, 420), bg: int = 255, fg: int = 0) -> Image.Image:
    """Render high-contrast text onto a PIL RGB image for real OCR testing."""
    img = Image.new("RGB", size, color=(bg, bg, bg))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
    y = 40
    for line in lines:
        draw.text((40, y), line, fill=(fg, fg, fg), font=font)
        y += 55
    return img


def _image_to_bytes(img: Image.Image, fmt: str) -> bytes:
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _images_to_scanned_pdf(images: list[Image.Image]) -> bytes:
    """Save PIL images as a rasterized PDF with zero embedded text."""
    buf = BytesIO()
    rgb_pages = [im.convert("RGB") for im in images]
    rgb_pages[0].save(buf, format="PDF", save_all=True, append_images=rgb_pages[1:])
    return buf.getvalue()


def test_digital_pdf_extraction_and_parsing() -> None:
    pdf_bytes = _build_digital_pdf(
        [[
            "Arogyaone Diagnostic Lab Report",
            "Date: 2026-12-20",
            "Hemoglobin: 14.2 g/dL 12.0 - 17.5",
            "Fasting Glucose: 94 mg/dL 70 - 99",
            "TSH: 2.1 uIU/mL 0.4 - 4.0",
        ]]
    )
    resp = client.post("/api/v1/reports/extract", files={"file": ("report.pdf", pdf_bytes, "application/pdf")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "EXTRACTION_SUCCESS"
    assert body["detected_format"] == "pdf"
    assert body["pages"][0]["extraction_method"] == "embedded_text"
    raw_labels = {obs["raw_label"] for obs in body["observations"]}
    assert {"Hemoglobin", "Fasting Glucose", "TSH"}.issubset(raw_labels)
    assert "2026-12-20" in body["report_dates"]


def test_scanned_pdf_ocr_extraction() -> None:
    img = _render_text_image(["Hemoglobin 13.8 g/dL", "Fasting Glucose 98 mg/dL"])
    pdf_bytes = _images_to_scanned_pdf([img])
    resp = client.post("/api/v1/reports/extract", files={"file": ("scanned.pdf", pdf_bytes, "application/pdf")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["pages"][0]["extraction_method"] == "ocr"
    assert body["pages"][0]["char_count"] > 0
    assert "hemoglobin" in body["extracted_text"].lower()


def test_jpg_image_ocr_extraction() -> None:
    img = _render_text_image(["Hemoglobin 14.5 g/dL", "Platelet Count 250 10^3/uL"])
    jpg_bytes = _image_to_bytes(img, "JPEG")
    resp = client.post("/api/v1/reports/extract", files={"file": ("lab.jpg", jpg_bytes, "image/jpeg")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["detected_format"] == "jpg"
    assert body["pages"][0]["extraction_method"] == "ocr"
    assert len(body["pages"][0]["text_blocks"]) > 0
    assert body["average_confidence"] > 0.0


def test_png_image_ocr_extraction() -> None:
    img = _render_text_image(["HbA1c 5.6 %", "Platelet Count 220 10^3/uL"])
    png_bytes = _image_to_bytes(img, "PNG")
    resp = client.post("/api/v1/reports/extract", files={"file": ("lab.png", png_bytes, "image/png")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["detected_format"] == "png"
    assert "hba1c" in body["extracted_text"].lower()


def test_multipage_mixed_pdf() -> None:
    digital_bytes = _build_digital_pdf([["Arogyaone Lab Report", "Hemoglobin: 14.0 g/dL 12.0 - 17.5"]])
    scanned_img = _render_text_image(["TSH 2.4 uIU/mL"])
    scanned_bytes = _images_to_scanned_pdf([scanned_img])

    merged = pdfium.PdfDocument.new()
    src1 = pdfium.PdfDocument(digital_bytes)
    src2 = pdfium.PdfDocument(scanned_bytes)
    merged.import_pages(src1)
    merged.import_pages(src2)
    out = BytesIO()
    merged.save(out)
    src1.close()
    src2.close()
    merged.close()

    resp = client.post("/api/v1/reports/extract", files={"file": ("mixed.pdf", out.getvalue(), "application/pdf")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["page_count"] == 2
    assert body["pages"][0]["extraction_method"] == "embedded_text"
    assert body["pages"][1]["extraction_method"] == "ocr"


def test_exif_rotated_image_extraction() -> None:
    img = _render_text_image(["Hemoglobin 15.1 g/dL"])
    rotated = img.rotate(90, expand=True)
    exif = rotated.getexif()
    exif[274] = 8  # Orientation=8 -> 270 CW / 90 CCW correction restores upright
    buf = BytesIO()
    rotated.save(buf, format="JPEG", exif=exif.tobytes())

    resp = client.post("/api/v1/reports/extract", files={"file": ("rotated.jpg", buf.getvalue(), "image/jpeg")})
    assert resp.status_code == 200
    assert "hemoglobin" in resp.json()["extracted_text"].lower()


def test_low_quality_blurred_image_clahe_fallback() -> None:
    img = _render_text_image(["Hemoglobin 13.4 g/dL"], bg=200, fg=120)
    blurred = img.filter(ImageFilter.GaussianBlur(radius=1.2))
    jpg_bytes = _image_to_bytes(blurred, "JPEG")

    resp = client.post("/api/v1/reports/extract", files={"file": ("blurry.jpg", jpg_bytes, "image/jpeg")})
    assert resp.status_code == 200
    assert resp.json()["detected_format"] == "jpg"


def test_empty_file_and_blank_png() -> None:
    empty_resp = client.post("/api/v1/reports/extract", files={"file": ("empty.pdf", b"", "application/pdf")})
    assert empty_resp.status_code == 422
    assert empty_resp.json()["error"]["code"] == "EMPTY_DOCUMENT"

    blank = Image.new("RGB", (400, 200), color=(255, 255, 255))
    blank_resp = client.post(
        "/api/v1/reports/extract",
        files={"file": ("blank.png", _image_to_bytes(blank, "PNG"), "image/png")},
    )
    assert blank_resp.status_code == 200
    assert blank_resp.json()["status"] == "EMPTY_DOCUMENT"


def test_corrupted_pdf_rejected() -> None:
    resp = client.post(
        "/api/v1/reports/extract",
        files={"file": ("bad.pdf", b"%PDF-1.4\nnot a valid pdf body", "application/pdf")},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "CORRUPTED_DOCUMENT"


def test_unsupported_and_spoofed_files_rejected() -> None:
    txt_resp = client.post("/api/v1/reports/extract", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert txt_resp.status_code == 415
    assert txt_resp.json()["error"]["code"] == "UNSUPPORTED_FILE"

    spoof_resp = client.post(
        "/api/v1/reports/extract",
        files={"file": ("fake.png", b"plain text masquerading as png", "image/png")},
    )
    assert spoof_resp.status_code == 415
    assert spoof_resp.json()["error"]["code"] == "UNSUPPORTED_FILE"


def test_oversized_upload_and_pdf_page_limit() -> None:
    oversized = b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024 + 64)
    size_resp = client.post("/api/v1/reports/extract", files={"file": ("big.pdf", oversized, "application/pdf")})
    assert size_resp.status_code == 413
    assert size_resp.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"

    many_pages = _build_digital_pdf([["Page text line for validation check."]] * 51)
    page_resp = client.post("/api/v1/reports/extract", files={"file": ("many.pdf", many_pages, "application/pdf")})
    assert page_resp.status_code == 422
    assert page_resp.json()["error"]["code"] == "PDF_PAGE_LIMIT_EXCEEDED"


def test_unknown_biomarker_diagnostic() -> None:
    pdf_bytes = _build_digital_pdf([["Arogyaone Lab Report", "Mystery Marker XYZ: 42.0 mg/dL"]])
    resp = client.post("/api/v1/reports/extract", files={"file": ("unknown.pdf", pdf_bytes, "application/pdf")})
    assert resp.status_code == 200
    body = resp.json()
    obs = body["observations"][0]
    assert obs["is_known_biomarker"] is False
    assert obs["canonical_name"] is None
    assert body["clinical_evaluations"][0]["clinical_evaluation_status"] == "CLINICAL_DATA_UNAVAILABLE"


def test_invalid_decimal_missing_unit_and_unit_mismatch() -> None:
    pdf_bytes = _build_digital_pdf(
        [[
            "Arogyaone Lab Report",
            "Hemoglobin: 13..5 g/dL",
            "Fasting Glucose: 95",
            "TSH: 2.5 g/dL",
        ]]
    )
    resp = client.post("/api/v1/reports/extract", files={"file": ("issues.pdf", pdf_bytes, "application/pdf")})
    assert resp.status_code == 200
    body = resp.json()
    by_label = {obs["raw_label"]: obs for obs in body["observations"]}

    assert by_label["Hemoglobin"]["value_status"] == "invalid"
    assert by_label["Hemoglobin"]["numeric_value"] is None
    assert by_label["Fasting Glucose"]["raw_unit"] is None
    assert by_label["Fasting Glucose"]["unit_status"] == "missing"
    assert by_label["TSH"]["raw_unit"] == "g/dL"

    diag_codes = {d["code"] for d in body["diagnostics"]}
    assert "INVALID_VALUE" in diag_codes


def test_partial_extraction_on_mixed_blank_page() -> None:
    pdf_bytes = _build_digital_pdf(
        [
            ["Arogyaone Diagnostic Report", "Hemoglobin: 14.1 g/dL 12.0 - 17.5"],
            [""],
        ]
    )
    resp = client.post("/api/v1/reports/extract", files={"file": ("partial.pdf", pdf_bytes, "application/pdf")})
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "PARTIAL_EXTRACTION"
    partial_diags = [d for d in body["diagnostics"] if d["code"] == "PARTIAL_EXTRACTION"]
    assert partial_diags
    assert 2 in partial_diags[0]["pages"]


def test_workspace_token_auth_when_enabled() -> None:
    secured_settings = Settings(
        _env_file=None,
        reports_require_workspace_token=True,
        workspace_token="secret-phase1-token",
    )
    secured_app = create_app(settings_override=secured_settings)
    secured_app.dependency_overrides[get_settings] = lambda: secured_settings
    secured_client = TestClient(secured_app)

    pdf_bytes = _build_digital_pdf([["Arogyaone Diagnostic Report", "Hemoglobin: 14.2 g/dL"]])

    unauth = secured_client.post("/api/v1/reports/extract", files={"file": ("r.pdf", pdf_bytes, "application/pdf")})
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHORIZED"

    bad = secured_client.post(
        "/api/v1/reports/extract",
        headers={"X-Workspace-Token": "wrong"},
        files={"file": ("r.pdf", pdf_bytes, "application/pdf")},
    )
    assert bad.status_code == 401

    ok = secured_client.post(
        "/api/v1/reports/extract",
        headers={"X-Workspace-Token": "secret-phase1-token"},
        files={"file": ("r.pdf", pdf_bytes, "application/pdf")},
    )
    assert ok.status_code == 200

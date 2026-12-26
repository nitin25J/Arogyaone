"""Hybrid in-memory PDF text extraction and CPU RapidOCR image extraction."""

from __future__ import annotations

from io import BytesIO
import threading
from typing import Literal

import cv2
import numpy as np
import pdfplumber
from PIL import Image, ImageOps
import pypdfium2 as pdfium
from rapidocr import RapidOCR

from app.schemas.reports import (
    DiagnosticStatus,
    ExtractionDiagnostic,
    PageExtractionResult,
    TextBoundingBox,
)


_OCR_LOCK = threading.Lock()
_OCR_ENGINE: RapidOCR | None = None

_MIN_EMBEDDED_CHARS = 25
_MIN_EMBEDDED_ALNUM = 15


def _get_ocr_engine() -> RapidOCR:
    """Lazily initialize a shared CPU RapidOCR instance."""
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        with _OCR_LOCK:
            if _OCR_ENGINE is None:
                _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def _run_rapidocr_on_rgb(rgb_array: np.ndarray) -> tuple[str, float, list[TextBoundingBox]]:
    """Run RapidOCR on an RGB numpy array and return (text, avg_conf, boxes)."""
    engine = _get_ocr_engine()
    result = engine(rgb_array)
    txts = getattr(result, "txts", None) or []
    scores = getattr(result, "scores", None) or []
    boxes = getattr(result, "boxes", None)
    if boxes is None:
        boxes = []

    blocks: list[TextBoundingBox] = []
    lines: list[str] = []
    confs: list[float] = []

    for idx, raw_txt in enumerate(txts):
        text = str(raw_txt).strip()
        if not text:
            continue
        conf = float(scores[idx]) if idx < len(scores) else 0.0
        conf = max(0.0, min(1.0, conf))
        raw_box = boxes[idx] if idx < len(boxes) else []
        norm_box = [[float(pt[0]), float(pt[1])] for pt in raw_box] if len(raw_box) > 0 else []
        lines.append(text)
        confs.append(conf)
        blocks.append(TextBoundingBox(text=text, confidence=round(conf, 4), box=norm_box))

    joined = "\n".join(lines)
    avg_conf = round(sum(confs) / len(confs), 4) if confs else 0.0
    return joined, avg_conf, blocks


def _apply_clahe_upscale(rgb_array: np.ndarray) -> np.ndarray:
    """Enhance low-contrast or small degraded scans via grayscale CLAHE + upscale."""
    gray = cv2.cvtColor(rgb_array, cv2.COLOR_RGB2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    height, width = enhanced.shape[:2]
    if min(height, width) < 900:
        enhanced = cv2.resize(enhanced, (width * 2, height * 2), interpolation=cv2.INTER_CUBIC)
    return cv2.cvtColor(enhanced, cv2.COLOR_GRAY2RGB)


def _extract_image_ocr(
    pil_image: Image.Image,
    *,
    low_confidence_threshold: float,
) -> tuple[str, float, list[TextBoundingBox], list[str]]:
    """Run RapidOCR on a PIL image with conditional CLAHE fallback."""
    rgb_image = pil_image.convert("RGB")
    rgb_array = np.asarray(rgb_image)
    text, avg_conf, blocks = _run_rapidocr_on_rgb(rgb_array)
    warnings: list[str] = []

    if not text.strip() or avg_conf < low_confidence_threshold:
        enhanced = _apply_clahe_upscale(rgb_array)
        enh_text, enh_conf, enh_blocks = _run_rapidocr_on_rgb(enhanced)
        if len(enh_text.strip()) > len(text.strip()) or (
            enh_text.strip() and enh_conf > avg_conf
        ):
            text, avg_conf, blocks = enh_text, enh_conf, enh_blocks
            warnings.append("Applied CLAHE contrast/upscale fallback for degraded image.")

    return text, avg_conf, blocks, warnings


def extract_document(
    data: bytes,
    detected_format: Literal["pdf", "jpg", "png"],
    *,
    ocr_render_scale: float = 2.0,
    low_confidence_threshold: float = 0.65,
) -> tuple[list[PageExtractionResult], list[ExtractionDiagnostic]]:
    """Extract per-page text and OCR confidence from a validated document."""
    pages: list[PageExtractionResult] = []
    diagnostics: list[ExtractionDiagnostic] = []

    if detected_format in {"jpg", "png"}:
        with Image.open(BytesIO(data)) as img:
            transposed = ImageOps.exif_transpose(img)
            text, avg_conf, blocks, warnings = _extract_image_ocr(
                transposed,
                low_confidence_threshold=low_confidence_threshold,
            )
        low_conf = bool(text.strip()) and avg_conf < low_confidence_threshold
        pages.append(
            PageExtractionResult(
                page_number=1,
                extraction_method="ocr",
                text=text,
                char_count=len(text),
                average_confidence=avg_conf,
                low_confidence=low_conf,
                text_blocks=blocks,
                warnings=warnings,
            )
        )
    else:
        pdf_doc = pdfium.PdfDocument(data)
        try:
            with pdfplumber.open(BytesIO(data)) as plumber_pdf:
                for page_idx, plumber_page in enumerate(plumber_pdf.pages):
                    page_num = page_idx + 1
                    embedded_text = (plumber_page.extract_text() or "").strip()
                    alnum_count = sum(1 for ch in embedded_text if ch.isalnum())

                    if len(embedded_text) >= _MIN_EMBEDDED_CHARS and alnum_count >= _MIN_EMBEDDED_ALNUM:
                        pages.append(
                            PageExtractionResult(
                                page_number=page_num,
                                extraction_method="embedded_text",
                                text=embedded_text,
                                char_count=len(embedded_text),
                                average_confidence=1.0,
                                low_confidence=False,
                                text_blocks=[],
                                warnings=[],
                            )
                        )
                    else:
                        pdfium_page = pdf_doc[page_idx]
                        try:
                            bitmap = pdfium_page.render(scale=ocr_render_scale)
                            pil_page = bitmap.to_pil()
                        finally:
                            pdfium_page.close()

                        text, avg_conf, blocks, warnings = _extract_image_ocr(
                            pil_page,
                            low_confidence_threshold=low_confidence_threshold,
                        )
                        low_conf = bool(text.strip()) and avg_conf < low_confidence_threshold
                        pages.append(
                            PageExtractionResult(
                                page_number=page_num,
                                extraction_method="ocr",
                                text=text,
                                char_count=len(text),
                                average_confidence=avg_conf,
                                low_confidence=low_conf,
                                text_blocks=blocks,
                                warnings=warnings,
                            )
                        )
        finally:
            pdf_doc.close()

    empty_pages = [p.page_number for p in pages if not p.text.strip()]
    low_conf_pages = [p.page_number for p in pages if p.low_confidence]

    if empty_pages and len(empty_pages) == len(pages):
        diagnostics.append(
            ExtractionDiagnostic(
                code=DiagnosticStatus.EMPTY_DOCUMENT,
                severity="warning",
                message="No readable text could be extracted from any page.",
                pages=empty_pages,
            )
        )
    elif empty_pages:
        diagnostics.append(
            ExtractionDiagnostic(
                code=DiagnosticStatus.PARTIAL_EXTRACTION,
                severity="warning",
                message="Some pages contained no readable text.",
                pages=empty_pages,
            )
        )

    if low_conf_pages:
        diagnostics.append(
            ExtractionDiagnostic(
                code=DiagnosticStatus.LOW_CONFIDENCE,
                severity="warning",
                message="OCR confidence fell below threshold on one or more pages.",
                pages=low_conf_pages,
            )
        )

    return pages, diagnostics

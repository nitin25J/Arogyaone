"""In-memory file signature, size, and structural validation for medical reports."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Literal

from PIL import Image, UnidentifiedImageError
import pypdfium2 as pdfium

from app.core.exceptions import AppException
from app.schemas.reports import FileValidationResult


_PDF_SIGNATURE = b"%PDF-"
_JPEG_SIGNATURE = b"\xff\xd8\xff"
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

_EXTENSION_TO_FORMAT: dict[str, Literal["pdf", "jpg", "png"]] = {
    ".pdf": "pdf",
    ".jpg": "jpg",
    ".jpeg": "jpg",
    ".png": "png",
}


def validate_document(
    data: bytes,
    filename: str | None,
    *,
    max_bytes: int,
    max_pdf_pages: int,
) -> FileValidationResult:
    """Validate uploaded report bytes in memory without trusting MIME headers."""
    size_bytes = len(data)
    if size_bytes == 0:
        raise AppException(
            status_code=422,
            code="EMPTY_DOCUMENT",
            message="Uploaded document is empty (0 bytes).",
        )

    if size_bytes > max_bytes:
        raise AppException(
            status_code=413,
            code="PAYLOAD_TOO_LARGE",
            message=f"Uploaded document exceeds maximum allowed size of {max_bytes} bytes.",
            details={"size_bytes": size_bytes, "max_bytes": max_bytes},
        )

    safe_name = Path(filename or "").name
    extension = Path(safe_name).suffix.lower()
    expected_format = _EXTENSION_TO_FORMAT.get(extension)
    if expected_format is None:
        raise AppException(
            status_code=415,
            code="UNSUPPORTED_FILE",
            message="Unsupported file extension. Only PDF, JPG/JPEG, and PNG files are allowed.",
            details={"extension": extension},
        )

    detected_format = _detect_magic_format(data)
    if detected_format != expected_format:
        raise AppException(
            status_code=415,
            code="UNSUPPORTED_FILE",
            message="File signature does not match the declared file extension.",
            details={"extension": extension, "detected_format": detected_format},
        )

    if detected_format == "pdf":
        page_count = _validate_pdf_structure(data, max_pdf_pages=max_pdf_pages)
    else:
        _validate_image_structure(data)
        page_count = 1

    return FileValidationResult(
        valid=True,
        detected_format=detected_format,
        extension=extension,
        size_bytes=size_bytes,
        page_count=page_count,
        encrypted=False,
    )


def _detect_magic_format(data: bytes) -> Literal["pdf", "jpg", "png"] | None:
    if data.startswith(_PDF_SIGNATURE):
        return "pdf"
    if data.startswith(_JPEG_SIGNATURE):
        return "jpg"
    if data.startswith(_PNG_SIGNATURE):
        return "png"
    return None


def _validate_image_structure(data: bytes) -> None:
    try:
        with Image.open(BytesIO(data)) as img:
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise AppException(
            status_code=422,
            code="CORRUPTED_DOCUMENT",
            message="Uploaded image file is corrupted or unreadable.",
        ) from exc


def _validate_pdf_structure(data: bytes, *, max_pdf_pages: int) -> int:
    pdf_doc: pdfium.PdfDocument | None = None
    try:
        pdf_doc = pdfium.PdfDocument(data)
        page_count = len(pdf_doc)
    except Exception as exc:
        detail_text = str(exc).lower()
        if "password" in detail_text or "encrypt" in detail_text:
            raise AppException(
                status_code=422,
                code="CORRUPTED_DOCUMENT",
                message="Encrypted or password-protected PDF documents are not supported.",
            ) from exc
        raise AppException(
            status_code=422,
            code="CORRUPTED_DOCUMENT",
            message="Uploaded PDF file is corrupted or structurally invalid.",
        ) from exc
    finally:
        if pdf_doc is not None:
            pdf_doc.close()

    if page_count <= 0:
        raise AppException(
            status_code=422,
            code="CORRUPTED_DOCUMENT",
            message="Uploaded PDF contains zero pages.",
        )

    if page_count > max_pdf_pages:
        raise AppException(
            status_code=422,
            code="PDF_PAGE_LIMIT_EXCEEDED",
            message=f"PDF page count ({page_count}) exceeds the maximum limit of {max_pdf_pages}.",
            details={"page_count": page_count, "max_pdf_pages": max_pdf_pages},
        )

    return page_count

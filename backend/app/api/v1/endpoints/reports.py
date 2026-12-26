"""Medical report upload, extraction, and clinical evaluation endpoint (stateless, in-memory)."""

from __future__ import annotations

import hmac
import logging

from fastapi import APIRouter, Depends, File, Form, Header, UploadFile
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.schemas.reports import PatientContextInput, ReportExtractionResponse
from app.services.reports_service import process_report_upload


logger = logging.getLogger("arogyaone.reports")
router = APIRouter()

_READ_CHUNK_BYTES = 256 * 1024  # 256 KB streaming chunks


def verify_workspace_token(
    x_workspace_token: str | None = Header(default=None, alias="X-Workspace-Token"),
    settings: Settings = Depends(get_settings),
) -> None:
    """Optionally enforce X-Workspace-Token using constant-time comparison."""
    if not settings.reports_require_workspace_token:
        return
    expected = (
        settings.workspace_token.get_secret_value()
        if settings.workspace_token is not None
        else ""
    )
    if not expected or not x_workspace_token or not hmac.compare_digest(x_workspace_token, expected):
        raise AppException(
            status_code=401,
            code="UNAUTHORIZED",
            message="Valid X-Workspace-Token header is required.",
        )


async def _read_bounded_upload(file: UploadFile, max_bytes: int) -> bytes:
    """Stream uploaded file in chunks and reject payloads exceeding max_bytes."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise AppException(
                status_code=413,
                code="PAYLOAD_TOO_LARGE",
                message=f"Uploaded document exceeds maximum allowed size of {max_bytes} bytes.",
                details={"max_bytes": max_bytes},
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "/extract",
    response_model=ReportExtractionResponse,
    summary="Extract text, parse biomarkers, and run MediPulse reference evaluation",
)
async def extract_medical_report(
    file: UploadFile = File(...),
    age_years: float | None = Form(default=None),
    biological_sex: str | None = Form(default=None),
    is_pregnant: bool | None = Form(default=None),
    gestational_trimester: int | None = Form(default=None),
    gestational_age_weeks: float | None = Form(default=None),
    fasting_confirmed: bool | None = Form(default=None),
    analytical_method: str | None = Form(default=None),
    institutional_context: str | None = Form(default=None),
    _: None = Depends(verify_workspace_token),
    settings: Settings = Depends(get_settings),
) -> ReportExtractionResponse:
    """Validate, extract text/OCR, and evaluate biomarkers strictly in memory."""
    try:
        patient_context = PatientContextInput(
            age_years=age_years,
            biological_sex=biological_sex.lower().strip() if biological_sex else None,  # type: ignore[arg-type]
            is_pregnant=is_pregnant,
            gestational_trimester=gestational_trimester,  # type: ignore[arg-type]
            gestational_age_weeks=gestational_age_weeks,
            fasting_confirmed=fasting_confirmed,
            analytical_method=analytical_method.strip() if analytical_method else None,
            institutional_context=institutional_context.strip() if institutional_context else None,
        )
    except ValidationError as exc:
        raise AppException(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Invalid optional patient context parameters.",
            details={"field_errors": [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]},
        ) from exc

    try:
        payload = await _read_bounded_upload(file, settings.reports_max_upload_bytes)
    finally:
        await file.close()

    result = process_report_upload(
        data=payload,
        filename=file.filename,
        settings=settings,
        patient_context=patient_context,
    )

    # Non-PII operational telemetry only — never log raw medical text, demographics, or biomarker values.
    logger.info(
        "Medical report processing completed: format=%s pages=%d status=%s observations=%d evaluated=%d",
        result.detected_format,
        result.page_count,
        result.status.value,
        len(result.observations),
        result.clinical_summary.evaluated_count if result.clinical_summary else 0,
    )
    return result

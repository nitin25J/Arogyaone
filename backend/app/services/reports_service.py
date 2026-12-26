"""Stateless medical report processing pipeline orchestrator (zero SQLite dependency)."""

from __future__ import annotations

import logging

from app.core.config import Settings
from app.providers.clinical import (
    ClinicalProviderRegistry,
    LoincFhirBiomarkerProvider,
    UnconfiguredReferenceIntervalProvider,
)
from app.schemas.reports import (
    DiagnosticStatus,
    ExtractionDiagnostic,
    PatientContextInput,
    ReportExtractionResponse,
)
from app.services.clinical_engine_adapter import MediPulseClinicalAdapter
from app.services.document_extraction import extract_document
from app.services.document_validation import validate_document
from app.services.nidaankosha_service import build_mapping_metadata, get_nidaankosha_resolver
from app.services.reference_range_comparator import compare_against_reported_range
from app.services.report_parser import parse_observations


logger = logging.getLogger("arogyaone.reports")


def _build_provider_registry(settings: Settings) -> ClinicalProviderRegistry:
    password = (
        settings.loinc_fhir_password.get_secret_value()
        if settings.loinc_fhir_password is not None
        else None
    )
    return ClinicalProviderRegistry(
        biomarker_provider=LoincFhirBiomarkerProvider(
            base_url=settings.loinc_fhir_base_url,
            username=settings.loinc_fhir_username,
            password=password,
            timeout_seconds=settings.loinc_fhir_timeout_seconds,
        ),
        reference_provider=UnconfiguredReferenceIntervalProvider(),
    )


def process_report_upload(
    data: bytes,
    filename: str | None,
    settings: Settings,
    *,
    patient_context: PatientContextInput | None = None,
) -> ReportExtractionResponse:
    """Validate, extract text/OCR, parse, and route to dynamic clinical providers strictly in memory."""
    validation = validate_document(
        data,
        filename,
        max_bytes=settings.reports_max_upload_bytes,
        max_pdf_pages=settings.reports_max_pdf_pages,
    )

    pages, extraction_diags = extract_document(
        data,
        validation.detected_format,
        ocr_render_scale=settings.reports_ocr_render_scale,
        low_confidence_threshold=settings.reports_low_confidence_threshold,
    )

    observations, report_dates, parse_diags = parse_observations(pages)

    registry = _build_provider_registry(settings)
    adapter = MediPulseClinicalAdapter(provider_registry=registry)

    (
        clinical_evaluations,
        unresolved_observations,
        inconclusive_observations,
        clinical_summary,
    ) = adapter.evaluate_observations(
        observations=observations,
        pages=pages,
        patient_context=patient_context,
    )

    resolution_diags: list[ExtractionDiagnostic] = []
    nk_resolver = get_nidaankosha_resolver(settings)
    for obs, eval_item in zip(observations, clinical_evaluations):
        eval_item.report_range_comparison = compare_against_reported_range(
            obs.numeric_value,
            obs.raw_unit,
            obs.reference_range,
        )
        if nk_resolver is not None:
            try:
                nk_res = nk_resolver.resolve(obs.raw_label, raw_unit=obs.raw_unit)
                eval_item.mapping = build_mapping_metadata(nk_res)
            except Exception as exc:  # pragma: no cover - defensive runtime guard
                logger.warning("NidaanKosha mapping failed for an observation: %s", type(exc).__name__)
        if eval_item.canonical_biomarker:
            obs.canonical_name = eval_item.canonical_biomarker
            obs.is_known_biomarker = True
        if eval_item.normalized_unit:
            obs.canonical_unit = eval_item.normalized_unit

        norm_status = eval_item.normalization_status
        if norm_status == "VALID":
            obs.unit_status = "matched" if obs.raw_unit else "missing"
        elif norm_status in ("UNKNOWN_BIOMARKER", "AMBIGUOUS_BIOMARKER"):
            obs.unit_status = "missing" if not obs.raw_unit else "unknown"
            resolution_diags.append(
                ExtractionDiagnostic(
                    code=DiagnosticStatus.UNKNOWN_LABEL,
                    severity="warning",
                    message=f"Unresolved biomarker label '{obs.raw_label}'.",
                    pages=[obs.page_number],
                    detail={"raw_label": obs.raw_label, "normalization_status": norm_status},
                )
            )
        elif norm_status == "MISSING_UNIT":
            obs.unit_status = "missing"
        elif norm_status in ("UNSUPPORTED_UNIT", "CONVERSION_FAILED"):
            obs.unit_status = "mismatch"
            resolution_diags.append(
                ExtractionDiagnostic(
                    code=DiagnosticStatus.UNIT_MISMATCH,
                    severity="warning",
                    message=f"Incompatible or unsupported unit '{obs.raw_unit}' for '{obs.canonical_name or obs.raw_label}'.",
                    pages=[obs.page_number],
                    detail={"raw_label": obs.raw_label, "raw_unit": obs.raw_unit},
                )
            )

    all_diagnostics = [*extraction_diags, *parse_diags, *resolution_diags]
    codes = {d.code for d in all_diagnostics}

    if DiagnosticStatus.EMPTY_DOCUMENT in codes:
        overall_status = DiagnosticStatus.EMPTY_DOCUMENT
    elif DiagnosticStatus.PARTIAL_EXTRACTION in codes:
        overall_status = DiagnosticStatus.PARTIAL_EXTRACTION
    elif DiagnosticStatus.LOW_CONFIDENCE in codes:
        overall_status = DiagnosticStatus.LOW_CONFIDENCE
    else:
        overall_status = DiagnosticStatus.EXTRACTION_SUCCESS
        all_diagnostics.insert(
            0,
            ExtractionDiagnostic(
                code=DiagnosticStatus.EXTRACTION_SUCCESS,
                severity="info",
                message="Document text extraction completed successfully.",
                pages=[p.page_number for p in pages],
            ),
        )

    extracted_text = "\n\n".join(p.text for p in pages if p.text.strip())
    non_empty_confs = [p.average_confidence for p in pages if p.text.strip()]
    avg_conf = (
        round(sum(non_empty_confs) / len(non_empty_confs), 4)
        if non_empty_confs
        else 0.0
    )

    return ReportExtractionResponse(
        status=overall_status,
        detected_format=validation.detected_format,
        page_count=validation.page_count,
        extracted_text=extracted_text,
        pages=pages,
        observations=observations,
        report_dates=report_dates,
        average_confidence=avg_conf,
        validation=validation,
        diagnostics=all_diagnostics,
        clinical_evaluations=clinical_evaluations,
        unresolved_observations=unresolved_observations,
        inconclusive_observations=inconclusive_observations,
        clinical_summary=clinical_summary,
    )

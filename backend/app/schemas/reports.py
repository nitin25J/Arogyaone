"""Pydantic v2 schemas for Phase 1 & Phase 2 medical report processing."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class DiagnosticStatus(str, Enum):
    """Structured diagnostic and extraction status codes."""

    EXTRACTION_SUCCESS = "EXTRACTION_SUCCESS"
    PARTIAL_EXTRACTION = "PARTIAL_EXTRACTION"
    EMPTY_DOCUMENT = "EMPTY_DOCUMENT"
    CORRUPTED_DOCUMENT = "CORRUPTED_DOCUMENT"
    UNSUPPORTED_FILE = "UNSUPPORTED_FILE"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    PDF_PAGE_LIMIT_EXCEEDED = "PDF_PAGE_LIMIT_EXCEEDED"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    UNKNOWN_LABEL = "UNKNOWN_LABEL"
    INVALID_VALUE = "INVALID_VALUE"
    UNIT_MISMATCH = "UNIT_MISMATCH"


class ExtractionDiagnostic(BaseModel):
    """Diagnostic warning or informational note produced during processing."""

    code: DiagnosticStatus
    severity: Literal["info", "warning", "error"]
    message: str
    pages: list[int] = Field(default_factory=list)
    detail: dict[str, Any] | None = None


class TextBoundingBox(BaseModel):
    """OCR text block with confidence score and polygon coordinates."""

    text: str
    confidence: float = Field(ge=0.0, le=1.0)
    box: list[list[float]] = Field(default_factory=list)


class PageExtractionResult(BaseModel):
    """Per-page extraction output and confidence metadata."""

    page_number: int = Field(ge=1)
    extraction_method: Literal["embedded_text", "ocr"]
    text: str
    char_count: int = Field(ge=0)
    average_confidence: float = Field(ge=0.0, le=1.0)
    low_confidence: bool = False
    text_blocks: list[TextBoundingBox] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ParsedObservation(BaseModel):
    """Single biomarker observation parsed from extracted report text."""

    raw_label: str
    canonical_name: str | None = None
    is_known_biomarker: bool
    raw_value: str
    numeric_value: float | None = None
    value_status: Literal["valid", "invalid", "missing"]
    raw_unit: str | None = None
    canonical_unit: str | None = None
    unit_status: Literal["matched", "missing", "mismatch", "unknown"]
    reference_range: str | None = None
    flag: str | None = None
    observed_date: str | None = None
    page_number: int = Field(ge=1)
    source_line: str
    confidence: float = Field(ge=0.0, le=1.0)


class FileValidationResult(BaseModel):
    """Result of in-memory file signature and structural validation."""

    valid: bool
    detected_format: Literal["pdf", "jpg", "png"]
    extension: str
    size_bytes: int = Field(ge=0)
    page_count: int = Field(ge=1)
    encrypted: bool = False


class PatientContextInput(BaseModel):
    """Optional validated patient context for reference interval selection (never inferred)."""

    age_years: float | None = Field(default=None, ge=0.0, le=125.0)
    biological_sex: Literal["male", "female"] | None = None
    is_pregnant: bool | None = None
    gestational_trimester: Literal[1, 2, 3] | None = None
    gestational_age_weeks: float | None = Field(default=None, ge=0.0, le=45.0)
    fasting_confirmed: bool | None = None
    analytical_method: str | None = Field(default=None, max_length=64)
    institutional_context: str | None = Field(default=None, max_length=64)


class ConversionAuditSchema(BaseModel):
    """Audit trail for deterministic unit conversion."""

    original_value: float
    original_unit: str
    converted_value: float
    standard_unit: str
    conversion_type: str
    formula_used: str
    handler_executed: str | None = None
    conversion_applied: bool = True


class MLMappingCandidateSchema(BaseModel):
    """Single uncalibrated ML-ranked LOINC candidate (never auto-selected)."""

    candidate_loinc: str
    rank: int = Field(ge=1)
    score: float
    score_type: str
    calibration_status: str
    requires_external_verification: bool = True


class ObservationMappingMetadata(BaseModel):
    """
    Dataset-derived deterministic mapping and optional ML candidate-ranking metadata.
    Never exposes NidaanKosha document_id values and never claims external verification
    unless independent verification actually occurred.
    """

    mapping_status: str
    mapping_source: Literal[
        "DATASET_MAPPING_CANDIDATE",
        "ML_CANDIDATE",
        "EXTERNALLY_VERIFIED_MAPPING",
        "UNRESOLVED",
    ] = "UNRESOLVED"
    dataset_mapping_status: str | None = None
    normalized_label: str | None = None
    lexical_unit: str | None = None
    candidate_loinc: str | None = None
    selected_loinc: str | None = None
    ml_status: str | None = None
    ml_candidates: list[MLMappingCandidateSchema] = Field(default_factory=list)
    external_terminology_verified: bool = False
    requires_external_verification: bool = True
    resolution_reason: str | None = None


class ReportRangeComparisonSchema(BaseModel):
    """Informational comparison strictly against the uploaded report's own printed range."""

    original_range_text: str | None = None
    lower_bound: float | None = None
    upper_bound: float | None = None
    lower_inclusive: bool | None = None
    upper_inclusive: bool | None = None
    range_unit: str | None = None
    comparison_status: Literal[
        "WITHIN_REPORTED_RANGE",
        "BELOW_REPORTED_RANGE",
        "ABOVE_REPORTED_RANGE",
        "RANGE_NOT_AVAILABLE",
        "RANGE_PARSE_FAILED",
        "UNIT_MISMATCH",
        "COMPARISON_UNAVAILABLE",
    ]
    provenance: str = "Source: Uploaded report printed range — informational only"


class AcademicGuidelineResultSchema(BaseModel):
    """Source-attributed academic-mode guideline context (never a medical diagnosis)."""

    status: Literal[
        "AVAILABLE",
        "INCONCLUSIVE",
        "UNIT_MISMATCH",
        "CLINICAL_DATA_UNAVAILABLE",
    ]
    rule_type: str | None = None
    category: str | None = None
    source_organization: str | None = None
    source_url: str | None = None
    licence: str | None = None
    limitation_note: str | None = None
    missing_context: list[str] | None = None
    reason: str = ""


class ClinicalEvaluatedObservation(BaseModel):
    """Observation combining preserved original lab data with MediPulse evaluation."""

    # Preserved original lab report fields (never overwritten)
    original_label: str
    original_value: str
    original_numeric_value: float | None = None
    original_unit: str | None = None
    original_reference_range: str | None = None
    original_lab_flag: str | None = None
    original_observed_date: str | None = None
    ocr_confidence: float = Field(ge=0.0, le=1.0)
    extraction_method: Literal["embedded_text", "ocr"]
    page_number: int = Field(ge=1)
    source_line: str

    # Separate MediPulse normalization & evaluation fields
    canonical_metric_id: str | None = None
    canonical_biomarker: str | None = None
    loinc_code: str | None = None
    normalized_value: float | None = None
    normalized_unit: str | None = None
    normalization_status: str
    observation_normalization_status: str | None = None
    unit_conversion_applied: bool = False
    conversion_audit: ConversionAuditSchema | None = None
    medipulse_reference_range: str | None = None
    clinical_evaluation_status: str
    clinical_flag: str | None = None
    is_abnormal: bool | None = None
    is_critical: bool = False
    clinical_explanation: str | None = None
    critical_alert_info: dict[str, Any] | None = None
    clinical_category: str | None = None
    warnings: list[str] = Field(default_factory=list)
    mapping: ObservationMappingMetadata | None = None
    report_range_comparison: ReportRangeComparisonSchema | None = None
    academic_guideline_evaluation: AcademicGuidelineResultSchema | None = None


class ClinicalEvaluationSummary(BaseModel):
    """Safe informational summary of clinical evaluation counts (no health_score or diagnosis)."""

    total_observations: int = Field(ge=0)
    evaluated_count: int = Field(ge=0)
    normal_count: int = Field(ge=0)
    abnormal_count: int = Field(ge=0)
    critical_count: int = Field(ge=0)
    unresolved_count: int = Field(ge=0)
    inconclusive_count: int = Field(ge=0)
    safety_notice: str = (
        "Reference-based informational evaluation only. Not a medical diagnosis, "
        "prescription, or substitute for qualified clinical review."
    )


class ReportExtractionResponse(BaseModel):
    """Top-level response returned by POST /api/v1/reports/extract."""

    status: DiagnosticStatus
    detected_format: Literal["pdf", "jpg", "png"]
    page_count: int = Field(ge=1)
    extracted_text: str
    pages: list[PageExtractionResult]
    observations: list[ParsedObservation]
    report_dates: list[str] = Field(default_factory=list)
    average_confidence: float = Field(ge=0.0, le=1.0)
    validation: FileValidationResult
    diagnostics: list[ExtractionDiagnostic] = Field(default_factory=list)

    # Phase 2 MediPulse Clinical Engine integration fields
    clinical_evaluations: list[ClinicalEvaluatedObservation] = Field(default_factory=list)
    unresolved_observations: list[ClinicalEvaluatedObservation] = Field(default_factory=list)
    inconclusive_observations: list[ClinicalEvaluatedObservation] = Field(default_factory=list)
    clinical_summary: ClinicalEvaluationSummary | None = None

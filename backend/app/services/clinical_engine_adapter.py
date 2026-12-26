"""Adapter connecting Arogyaone OCR/parser outputs to dynamic providers and MediPulse algorithms."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any, Literal
import uuid

from app.providers.clinical import ClinicalProviderRegistry
from app.schemas.reports import (
    ClinicalEvaluatedObservation,
    ClinicalEvaluationSummary,
    ConversionAuditSchema,
    PageExtractionResult,
    ParsedObservation,
    PatientContextInput,
)


def ensure_medipulse_on_path() -> Path:
    """Ensure MediPulse_Clinical_Engine root is on sys.path for algorithm imports."""
    medipulse_root = Path(__file__).resolve().parents[3] / "MediPulse_Clinical_Engine"
    root_str = str(medipulse_root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    return medipulse_root


ensure_medipulse_on_path()

from clinical_engine.domain.schemas import (  # noqa: E402
    ClinicalFinding,
    IngestionStatus,
    MetricStatus,
    NormalizedObservation,
    ParsingStatus,
    RawObservation,
    SourceLocation,
)
from clinical_engine.pipeline.engine import DiagnosticEngine  # noqa: E402
from clinical_engine.pipeline.normalizer import (  # noqa: E402
    ObservationNormalizer,
    UnitLexicalNormalizer,
)


_VALUE_STATUS_TO_PARSING: dict[str, ParsingStatus] = {
    "valid": ParsingStatus.PARSED,
    "invalid": ParsingStatus.NON_NUMERIC_RESULT,
    "missing": ParsingStatus.MISSING_VALUE,
}

_UNRESOLVED_INGESTION_STATUSES = {
    IngestionStatus.UNKNOWN_BIOMARKER,
    IngestionStatus.AMBIGUOUS_BIOMARKER,
    IngestionStatus.NON_NUMERIC_RESULT,
    IngestionStatus.MISSING_VALUE,
    IngestionStatus.MISSING_UNIT,
    IngestionStatus.UNSUPPORTED_UNIT,
    IngestionStatus.CONVERSION_FAILED,
    IngestionStatus.EXTRACTION_FAILED,
}


class MediPulseClinicalAdapter:
    """
    Stateless adapter orchestrating dynamic clinical providers and MediPulse algorithms.
    Never loads local SQLite databases or static clinical fallback data.
    """

    def __init__(
        self,
        *,
        provider_registry: ClinicalProviderRegistry | None = None,
        repository: Any | None = None,
    ) -> None:
        self._provider_registry = provider_registry or ClinicalProviderRegistry()
        self._repository = repository
        self._normalizer = ObservationNormalizer(repository=repository) if repository is not None else None
        self._engine = DiagnosticEngine(repository=repository) if repository is not None else None

    @staticmethod
    def _to_raw_observation(
        obs: ParsedObservation,
        extraction_method: Literal["embedded_text", "ocr"],
    ) -> RawObservation:
        parsing_status = _VALUE_STATUS_TO_PARSING.get(obs.value_status, ParsingStatus.PARSED)
        return RawObservation(
            raw_label=obs.raw_label,
            raw_value_text=obs.raw_value,
            detected_value=obs.numeric_value,
            raw_unit=obs.raw_unit,
            source_location=SourceLocation(page_number=obs.page_number),
            extraction_method=extraction_method,
            extraction_confidence=obs.confidence,
            parsing_status=parsing_status,
            raw_row_content=obs.source_line,
        )

    @staticmethod
    def _format_conversion_audit(norm: NormalizedObservation) -> ConversionAuditSchema | None:
        audit = norm.conversion_audit
        if audit is None:
            return None
        return ConversionAuditSchema(
            original_value=audit.original_value,
            original_unit=audit.original_unit,
            converted_value=audit.converted_value,
            standard_unit=audit.standard_unit,
            conversion_type=audit.conversion_type,
            formula_used=audit.formula_used,
            handler_executed=audit.handler_executed,
            conversion_applied=(audit.conversion_type != "IDENTITY"),
        )

    @staticmethod
    def _sanitize_explanation(finding: ClinicalFinding) -> str:
        note = finding.clinical_note
        if finding.is_critical:
            return (
                f"{note} Critical reference threshold exceeded; "
                "please seek prompt professional medical review."
            )
        return note

    def evaluate_observations(
        self,
        observations: list[ParsedObservation],
        pages: list[PageExtractionResult],
        patient_context: PatientContextInput | None = None,
    ) -> tuple[
        list[ClinicalEvaluatedObservation],
        list[ClinicalEvaluatedObservation],
        list[ClinicalEvaluatedObservation],
        ClinicalEvaluationSummary,
    ]:
        """Evaluate observations via configured provider/repository or return CLINICAL_DATA_UNAVAILABLE."""
        page_methods: dict[int, Literal["embedded_text", "ocr"]] = {
            p.page_number: p.extraction_method for p in pages
        }

        # When no external reference-interval provider is configured (and no injected test repo),
        # still run independent observation normalization (value preservation + lexical unit
        # normalization) while keeping clinical_evaluation_status as CLINICAL_DATA_UNAVAILABLE.
        if self._repository is None or self._normalizer is None or self._engine is None:
            unavailable_items: list[ClinicalEvaluatedObservation] = []
            for obs in observations:
                method = page_methods.get(obs.page_number, "embedded_text")
                lex_unit, unit_err = UnitLexicalNormalizer.normalize_unit(obs.raw_unit)
                norm_warnings: list[str] = [
                    "Clinical evaluation unavailable: no external reference provider configured."
                ]
                if unit_err:
                    norm_warnings.append(f"Unit normalization notice: {unit_err}")

                if obs.value_status == "valid" and obs.numeric_value is not None:
                    obs_norm_status = "UNSUPPORTED_UNIT" if unit_err else "VALID"
                    norm_val: float | None = obs.numeric_value
                    norm_unit: str | None = lex_unit
                elif obs.value_status == "missing":
                    obs_norm_status = "MISSING_VALUE"
                    norm_val = None
                    norm_unit = lex_unit
                else:
                    obs_norm_status = "NON_NUMERIC_RESULT"
                    norm_val = None
                    norm_unit = lex_unit

                item = ClinicalEvaluatedObservation(
                    original_label=obs.raw_label,
                    original_value=obs.raw_value,
                    original_numeric_value=obs.numeric_value,
                    original_unit=obs.raw_unit,
                    original_reference_range=obs.reference_range,
                    original_lab_flag=obs.flag,
                    original_observed_date=obs.observed_date,
                    ocr_confidence=obs.confidence,
                    extraction_method=method,
                    page_number=obs.page_number,
                    source_line=obs.source_line,
                    canonical_metric_id=None,
                    canonical_biomarker=None,
                    loinc_code=None,
                    normalized_value=norm_val,
                    normalized_unit=norm_unit,
                    normalization_status=obs_norm_status,
                    observation_normalization_status=obs_norm_status,
                    unit_conversion_applied=False,
                    conversion_audit=None,
                    medipulse_reference_range=None,
                    clinical_evaluation_status="CLINICAL_DATA_UNAVAILABLE",
                    clinical_flag="Clinical Data Unavailable",
                    is_abnormal=None,
                    is_critical=False,
                    clinical_explanation=(
                        "External clinical reference providers are not configured; "
                        "original laboratory values and reference ranges are preserved without evaluation."
                    ),
                    warnings=norm_warnings,
                )
                unavailable_items.append(item)

            summary = ClinicalEvaluationSummary(
                total_observations=len(unavailable_items),
                evaluated_count=0,
                normal_count=0,
                abnormal_count=0,
                critical_count=0,
                unresolved_count=len(unavailable_items),
                inconclusive_count=0,
            )
            return unavailable_items, list(unavailable_items), [], summary

        request_doc_id = f"req_{uuid.uuid4().hex[:12]}"
        ctx = patient_context or PatientContextInput()

        raw_pairs: list[tuple[ParsedObservation, Literal["embedded_text", "ocr"], RawObservation]] = []
        for obs in observations:
            method = page_methods.get(obs.page_number, "embedded_text")
            raw_obs = self._to_raw_observation(obs, method)
            raw_pairs.append((obs, method, raw_obs))

        normalized_list = self._normalizer.normalize_observations(
            [item[2] for item in raw_pairs],
            source_document_id=request_doc_id,
        )

        fasting_blocked_indices: set[int] = set()
        eligible_for_engine: list[NormalizedObservation] = []
        for idx, norm in enumerate(normalized_list):
            if norm.ingestion_status == IngestionStatus.VALID and norm.canonical_metric_id:
                clin_ctx = self._repository.get_clinical_context(norm.canonical_metric_id)
                if clin_ctx is not None and clin_ctx.fasting_required and ctx.fasting_confirmed is not True:
                    fasting_blocked_indices.add(idx)
                    continue
                eligible_for_engine.append(norm)

        report = self._engine.analyze_normalized_observations(
            eligible_for_engine,
            gender=ctx.biological_sex,
            age_years=ctx.age_years,
            is_pregnant=ctx.is_pregnant,
            gestational_age_weeks=ctx.gestational_age_weeks,
            gestational_trimester=ctx.gestational_trimester,
            institutional_context=ctx.institutional_context,
        )

        findings_by_metric: dict[str, ClinicalFinding] = {
            f.metric_id.lower(): f for f in report.findings
        }

        all_evaluated: list[ClinicalEvaluatedObservation] = []
        unresolved: list[ClinicalEvaluatedObservation] = []
        inconclusive: list[ClinicalEvaluatedObservation] = []

        normal_count = 0
        abnormal_count = 0
        critical_count = 0
        evaluated_count = 0

        for idx, (orig, method, _raw) in enumerate(raw_pairs):
            norm = normalized_list[idx]
            audit_schema = self._format_conversion_audit(norm)
            warnings = list(norm.validation_messages)

            if idx in fasting_blocked_indices:
                reason = (
                    "Fasting status is unconfirmed; fasting sample confirmation is required "
                    "before evaluating against fasting reference intervals."
                    if ctx.fasting_confirmed is None
                    else "Non-fasting sample cannot be evaluated against fasting reference intervals."
                )
                warnings.append(reason)
                item = ClinicalEvaluatedObservation(
                    original_label=orig.raw_label,
                    original_value=orig.raw_value,
                    original_numeric_value=orig.numeric_value,
                    original_unit=orig.raw_unit,
                    original_reference_range=orig.reference_range,
                    original_lab_flag=orig.flag,
                    original_observed_date=orig.observed_date,
                    ocr_confidence=orig.confidence,
                    extraction_method=method,
                    page_number=orig.page_number,
                    source_line=orig.source_line,
                    canonical_metric_id=norm.canonical_metric_id,
                    canonical_biomarker=norm.canonical_biomarker_name,
                    loinc_code=norm.resolved_loinc_code or norm.loinc_code,
                    normalized_value=norm.normalized_value,
                    normalized_unit=norm.normalized_unit,
                    normalization_status=norm.ingestion_status.value,
                    conversion_audit=audit_schema,
                    medipulse_reference_range=None,
                    clinical_evaluation_status="INCONCLUSIVE",
                    clinical_flag="Inconclusive",
                    is_abnormal=None,
                    is_critical=False,
                    clinical_explanation=reason,
                    warnings=warnings,
                )
                all_evaluated.append(item)
                inconclusive.append(item)
                continue

            if norm.ingestion_status != IngestionStatus.VALID or not norm.canonical_metric_id:
                status_label = (
                    "UNRESOLVED"
                    if norm.ingestion_status in _UNRESOLVED_INGESTION_STATUSES
                    else "INCONCLUSIVE"
                )
                item = ClinicalEvaluatedObservation(
                    original_label=orig.raw_label,
                    original_value=orig.raw_value,
                    original_numeric_value=orig.numeric_value,
                    original_unit=orig.raw_unit,
                    original_reference_range=orig.reference_range,
                    original_lab_flag=orig.flag,
                    original_observed_date=orig.observed_date,
                    ocr_confidence=orig.confidence,
                    extraction_method=method,
                    page_number=orig.page_number,
                    source_line=orig.source_line,
                    canonical_metric_id=norm.canonical_metric_id,
                    canonical_biomarker=norm.canonical_biomarker_name,
                    loinc_code=norm.resolved_loinc_code or norm.loinc_code,
                    normalized_value=norm.normalized_value,
                    normalized_unit=norm.normalized_unit,
                    normalization_status=norm.ingestion_status.value,
                    conversion_audit=audit_schema,
                    medipulse_reference_range=None,
                    clinical_evaluation_status=status_label,
                    clinical_flag="Unresolved" if status_label == "UNRESOLVED" else "Inconclusive",
                    is_abnormal=None,
                    is_critical=False,
                    clinical_explanation=norm.inconclusive_reason,
                    warnings=warnings,
                )
                all_evaluated.append(item)
                if status_label == "UNRESOLVED":
                    unresolved.append(item)
                else:
                    inconclusive.append(item)
                continue

            finding = findings_by_metric.get(norm.canonical_metric_id.lower())
            if finding is None:
                item = ClinicalEvaluatedObservation(
                    original_label=orig.raw_label,
                    original_value=orig.raw_value,
                    original_numeric_value=orig.numeric_value,
                    original_unit=orig.raw_unit,
                    original_reference_range=orig.reference_range,
                    original_lab_flag=orig.flag,
                    original_observed_date=orig.observed_date,
                    ocr_confidence=orig.confidence,
                    extraction_method=method,
                    page_number=orig.page_number,
                    source_line=orig.source_line,
                    canonical_metric_id=norm.canonical_metric_id,
                    canonical_biomarker=norm.canonical_biomarker_name,
                    loinc_code=norm.resolved_loinc_code or norm.loinc_code,
                    normalized_value=norm.normalized_value,
                    normalized_unit=norm.normalized_unit,
                    normalization_status=norm.ingestion_status.value,
                    conversion_audit=audit_schema,
                    medipulse_reference_range=None,
                    clinical_evaluation_status="INCONCLUSIVE",
                    clinical_flag="Inconclusive",
                    is_abnormal=None,
                    is_critical=False,
                    clinical_explanation="No evaluation produced by clinical engine.",
                    warnings=warnings,
                )
                all_evaluated.append(item)
                inconclusive.append(item)
                continue

            is_inconclusive = finding.status in (MetricStatus.INCONCLUSIVE, MetricStatus.UNKNOWN)
            eval_status = "INCONCLUSIVE" if is_inconclusive else "EVALUATED"
            item = ClinicalEvaluatedObservation(
                original_label=orig.raw_label,
                original_value=orig.raw_value,
                original_numeric_value=orig.numeric_value,
                original_unit=orig.raw_unit,
                original_reference_range=orig.reference_range,
                original_lab_flag=orig.flag,
                original_observed_date=orig.observed_date,
                ocr_confidence=orig.confidence,
                extraction_method=method,
                page_number=orig.page_number,
                source_line=orig.source_line,
                canonical_metric_id=norm.canonical_metric_id,
                canonical_biomarker=finding.biomarker_name or norm.canonical_biomarker_name,
                loinc_code=finding.resolved_loinc_code or finding.loinc_code or norm.loinc_code,
                normalized_value=norm.normalized_value,
                normalized_unit=norm.normalized_unit,
                normalization_status=norm.ingestion_status.value,
                conversion_audit=audit_schema,
                medipulse_reference_range=finding.reference_range_text,
                clinical_evaluation_status=eval_status,
                clinical_flag=finding.status.value,
                is_abnormal=None if is_inconclusive else finding.is_abnormal,
                is_critical=finding.is_critical,
                clinical_explanation=self._sanitize_explanation(finding),
                critical_alert_info=finding.critical_alert_info,
                clinical_category=finding.clinical_category,
                warnings=warnings,
            )
            all_evaluated.append(item)
            if is_inconclusive:
                inconclusive.append(item)
            else:
                evaluated_count += 1
                if finding.is_critical:
                    critical_count += 1
                if finding.is_abnormal:
                    abnormal_count += 1
                else:
                    normal_count += 1

        summary = ClinicalEvaluationSummary(
            total_observations=len(all_evaluated),
            evaluated_count=evaluated_count,
            normal_count=normal_count,
            abnormal_count=abnormal_count,
            critical_count=critical_count,
            unresolved_count=len(unresolved),
            inconclusive_count=len(inconclusive),
        )
        return all_evaluated, unresolved, inconclusive, summary

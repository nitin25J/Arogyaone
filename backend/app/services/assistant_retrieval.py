"""Allow-listed, read-only database retrieval tools for the grounded AI assistant."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import Source
from app.schemas.assistant import AssistantRecordReference, AssistantToolExecution
from app.schemas.common import SourceSummary
from app.schemas.comparison import FacilityComparisonRequest
from app.schemas.cost_estimate import CostEstimateItemRequest, CostEstimateRequest
from app.services import (
    comparison_service,
    cost_estimation_service,
    diagnostic_prices_service,
    facilities_service,
    medicines_service,
    procedure_prices_service,
    professionals_service,
    services_service,
    sources_service,
)
from app.utils.provenance import to_source_summary


# ---------------------------------------------------------------------------
# Strict Pydantic argument schemas for the 9 allow-listed read tools
# ---------------------------------------------------------------------------

class SearchFacilitiesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str | None = Field(default=None, max_length=100)
    district: str | None = Field(default=None, max_length=100)
    hospital_type: str | None = Field(default=None, max_length=64)
    empanelment_type: str | None = Field(default=None, max_length=32)
    specialty_codes: list[str] | None = Field(default=None, max_length=10)
    limit: int = Field(default=5, ge=1, le=10)


class SearchProfessionalsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str | None = Field(default=None, max_length=100)
    category: str | None = Field(default=None, max_length=64)
    registering_council: str | None = Field(default=None, max_length=160)
    limit: int = Field(default=5, ge=1, le=10)


class SearchServicesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str | None = Field(default=None, max_length=100)
    service_type: str | None = Field(default=None, max_length=64)
    category: str | None = Field(default=None, max_length=100)
    limit: int = Field(default=5, ge=1, le=10)


class SearchDiagnosticPricesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str | None = Field(default=None, max_length=100)
    service_type: str | None = Field(default=None, max_length=64)
    category: str | None = Field(default=None, max_length=100)
    exclude_missing_price: bool = False
    limit: int = Field(default=5, ge=1, le=10)


class SearchProcedurePricesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str | None = Field(default=None, max_length=100)
    section: str | None = Field(default=None, max_length=200)
    include_deleted: bool = False
    limit: int = Field(default=5, ge=1, le=10)


class SearchMedicinesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    q: str | None = Field(default=None, max_length=100)
    exclude_zero_mrp: bool = False
    mrp_max: Decimal | None = Field(default=None, ge=0)
    limit: int = Field(default=5, ge=1, le=10)


class EstimateReferenceCostArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[CostEstimateItemRequest] = Field(min_length=1, max_length=25)


class CompareFacilitiesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hospital_ids: list[str] = Field(min_length=2, max_length=5)


class GetSourceInformationArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: str | None = Field(default=None, max_length=64)
    q: str | None = Field(default=None, max_length=100)


@dataclass
class RetrievalAccumulator:
    """Collects verified database records, sources, scopes, and notices across tool turns."""

    referenced_records: list[AssistantRecordReference] = field(default_factory=list)
    _record_keys: set[tuple[str, str]] = field(default_factory=set)
    source_ids: set[str] = field(default_factory=set)
    sources_by_id: dict[str, SourceSummary] = field(default_factory=dict)
    pricing_scopes: list[str] = field(default_factory=list)
    unavailable_notices: list[str] = field(default_factory=list)
    tool_executions: list[AssistantToolExecution] = field(default_factory=list)

    def add_record(self, rec: AssistantRecordReference) -> None:
        key = (rec.entity_type, rec.entity_id)
        if key not in self._record_keys:
            self._record_keys.add(key)
            self.referenced_records.append(rec)
        if rec.source_id:
            self.source_ids.add(rec.source_id)
        if rec.pricing_scope and rec.pricing_scope not in self.pricing_scopes:
            self.pricing_scopes.append(rec.pricing_scope)

    def add_notice(self, notice: str | None) -> None:
        if notice and notice not in self.unavailable_notices:
            self.unavailable_notices.append(notice)

    def register_sources_from_db(self, db: Session) -> None:
        """Fetch full SourceSummary records for all referenced source_ids in one query."""
        missing_ids = [sid for sid in self.source_ids if sid not in self.sources_by_id]
        if not missing_ids:
            return
        rows = db.execute(
            select(Source).where(Source.source_id.in_(missing_ids))
        ).scalars().all()
        for src in rows:
            summary = to_source_summary(src)
            self.sources_by_id[src.source_id] = summary
            if summary.pricing_scope and summary.pricing_scope not in self.pricing_scopes:
                self.pricing_scopes.append(summary.pricing_scope)
        for rec in self.referenced_records:
            if rec.source_id and rec.source_id in self.sources_by_id and not rec.source_name:
                rec.source_name = self.sources_by_id[rec.source_id].source_name


def _exec_search_facilities(
    db: Session, args: SearchFacilitiesArgs, acc: RetrievalAccumulator
) -> dict[str, Any]:
    res = facilities_service.list_facilities(
        db,
        q=args.q,
        district=args.district,
        hospital_type=args.hospital_type,
        empanelment_type=args.empanelment_type,
        specialty_codes=args.specialty_codes,
        page=1,
        page_size=args.limit,
    )
    for item in res.items:
        acc.add_record(
            AssistantRecordReference(
                entity_type="facility",
                entity_id=item.hospital_id,
                label=f"{item.hospital_name} ({item.location.district})",
                source_id=item.source_id,
            )
        )
        if not item.location.has_coordinates:
            acc.add_notice(
                "Facility street addresses, PIN codes, and geographic coordinates are unavailable (NULL)."
            )
    acc.register_sources_from_db(db)
    return {
        "total_matches": res.pagination.total_items,
        "returned_count": len(res.items),
        "items": [i.model_dump(mode="json") for i in res.items],
    }


def _exec_search_professionals(
    db: Session, args: SearchProfessionalsArgs, acc: RetrievalAccumulator
) -> dict[str, Any]:
    res = professionals_service.list_professionals(
        db,
        q=args.q,
        category=args.category,
        registering_council=args.registering_council,
        page=1,
        page_size=args.limit,
    )
    for item in res.items:
        acc.add_record(
            AssistantRecordReference(
                entity_type="professional",
                entity_id=item.doctor_id,
                label=f"{item.doctor_name} ({item.doctor_category})",
                source_id=item.source_id,
            )
        )
    if res.meta.notice:
        acc.add_notice(res.meta.notice)
    acc.register_sources_from_db(db)
    return {
        "total_matches": res.pagination.total_items,
        "returned_count": len(res.items),
        "items": [i.model_dump(mode="json") for i in res.items],
        "notice": res.meta.notice,
    }


def _exec_search_services(
    db: Session, args: SearchServicesArgs, acc: RetrievalAccumulator
) -> dict[str, Any]:
    res = services_service.list_services(
        db,
        q=args.q,
        service_type=args.service_type,
        category=args.category,
        page=1,
        page_size=args.limit,
    )
    for item in res.items:
        acc.add_record(
            AssistantRecordReference(
                entity_type="service",
                entity_id=item.service_id,
                label=f"{item.service_name} ({item.service_type})",
                source_id=item.source_id,
            )
        )
        if item.diagnostic_price and item.diagnostic_price.is_price_missing:
            acc.add_notice(
                f"Diagnostic service '{item.service_name}' has no published reference price (NULL)."
            )
    acc.add_notice("General medical services are catalog items and are not linked to individual hospitals.")
    acc.register_sources_from_db(db)
    return {
        "total_matches": res.pagination.total_items,
        "returned_count": len(res.items),
        "items": [i.model_dump(mode="json") for i in res.items],
    }


def _exec_search_diagnostic_prices(
    db: Session, args: SearchDiagnosticPricesArgs, acc: RetrievalAccumulator
) -> dict[str, Any]:
    res = diagnostic_prices_service.list_diagnostic_prices(
        db,
        q=args.q,
        service_type=args.service_type,
        category=args.category,
        exclude_missing_price=args.exclude_missing_price,
        page=1,
        page_size=args.limit,
    )
    for item in res.items:
        acc.add_record(
            AssistantRecordReference(
                entity_type="diagnostic_price",
                entity_id=item.diagnostic_id,
                label=item.service_name,
                source_id=item.source_id,
                pricing_scope=item.price_scope,
            )
        )
        if item.is_price_missing:
            acc.add_notice(
                f"Diagnostic '{item.diagnostic_id}' ({item.service_name}) has no source-listed price (NULL)."
            )
    acc.register_sources_from_db(db)
    return {
        "total_matches": res.pagination.total_items,
        "returned_count": len(res.items),
        "items": [i.model_dump(mode="json") for i in res.items],
    }


def _exec_search_procedure_prices(
    db: Session, args: SearchProcedurePricesArgs, acc: RetrievalAccumulator
) -> dict[str, Any]:
    res = procedure_prices_service.list_procedure_prices(
        db,
        q=args.q,
        section=args.section,
        include_deleted=args.include_deleted,
        page=1,
        page_size=args.limit,
    )
    for item in res.items:
        acc.add_record(
            AssistantRecordReference(
                entity_type="procedure_price",
                entity_id=item.procedure_id,
                label=f"{item.procedure_name} [{item.section}]",
                source_id=item.source_id,
                pricing_scope=item.tariff_scope,
            )
        )
        if item.is_deleted_or_cross_ref:
            acc.add_notice(
                f"Procedure '{item.procedure_id}' is marked deleted or cross-referenced in source data."
            )
    acc.register_sources_from_db(db)
    return {
        "total_matches": res.pagination.total_items,
        "returned_count": len(res.items),
        "items": [i.model_dump(mode="json") for i in res.items],
    }


def _exec_search_medicines(
    db: Session, args: SearchMedicinesArgs, acc: RetrievalAccumulator
) -> dict[str, Any]:
    res = medicines_service.list_medicines(
        db,
        q=args.q,
        exclude_zero_mrp=args.exclude_zero_mrp,
        mrp_max=args.mrp_max,
        page=1,
        page_size=args.limit,
    )
    for item in res.items:
        acc.add_record(
            AssistantRecordReference(
                entity_type="medicine",
                entity_id=str(item.drug_code),
                label=f"{item.generic_name} ({item.unit_size})",
                source_id=item.source_id,
                pricing_scope=item.pricing_scope,
            )
        )
        if item.is_zero_mrp and item.mrp_notice:
            acc.add_notice(item.mrp_notice)
    acc.register_sources_from_db(db)
    return {
        "total_matches": res.pagination.total_items,
        "returned_count": len(res.items),
        "items": [i.model_dump(mode="json") for i in res.items],
    }


def _exec_estimate_reference_cost(
    db: Session, args: EstimateReferenceCostArgs, acc: RetrievalAccumulator
) -> dict[str, Any]:
    res = cost_estimation_service.calculate_cost_estimate(
        db,
        CostEstimateRequest(items=args.items),
    )
    for src in res.sources:
        acc.source_ids.add(src.source_id)
        acc.sources_by_id[src.source_id] = src
    for line in res.items:
        acc.add_record(
            AssistantRecordReference(
                entity_type=f"cost_estimate_{line.item_type}",
                entity_id=line.item_id,
                label=line.description,
                source_id=line.source_id,
                source_name=line.source_name,
                pricing_scope=line.pricing_scope,
                notes=line.warnings,
            )
        )
    acc.add_notice(res.patient_payable_unavailable_reason)
    for warn in res.warnings:
        acc.add_notice(warn)
    acc.register_sources_from_db(db)
    return res.model_dump(mode="json")


def _exec_compare_facilities(
    db: Session, args: CompareFacilitiesArgs, acc: RetrievalAccumulator
) -> dict[str, Any]:
    res = comparison_service.compare_facilities(
        db,
        FacilityComparisonRequest(hospital_ids=args.hospital_ids),
    )
    for src in res.sources:
        acc.source_ids.add(src.source_id)
        acc.sources_by_id[src.source_id] = src
    for fac in res.facilities:
        acc.add_record(
            AssistantRecordReference(
                entity_type="facility_comparison",
                entity_id=fac.hospital_id,
                label=f"{fac.hospital_name} ({fac.district})",
                source_id=fac.source_id,
            )
        )
    for notice in res.data_coverage_notices:
        acc.add_notice(notice)
    acc.register_sources_from_db(db)
    return res.model_dump(mode="json")


def _exec_get_source_information(
    db: Session, args: GetSourceInformationArgs, acc: RetrievalAccumulator
) -> dict[str, Any]:
    if args.source_id:
        detail = sources_service.get_source_detail(db, args.source_id)
        acc.source_ids.add(detail.source_id)
        acc.register_sources_from_db(db)
        acc.add_record(
            AssistantRecordReference(
                entity_type="source",
                entity_id=detail.source_id,
                label=detail.source_name,
                source_id=detail.source_id,
                source_name=detail.source_name,
                pricing_scope=detail.pricing_scope,
            )
        )
        return detail.model_dump(mode="json")

    res = sources_service.list_sources(db, q=args.q)
    for item in res.items:
        acc.source_ids.add(item.source_id)
        acc.add_record(
            AssistantRecordReference(
                entity_type="source",
                entity_id=item.source_id,
                label=item.source_name,
                source_id=item.source_id,
                source_name=item.source_name,
                pricing_scope=item.pricing_scope,
            )
        )
    acc.register_sources_from_db(db)
    return res.model_dump(mode="json")


@dataclass(frozen=True)
class ToolDefinition:
    """Server-side registered read-only assistant tool specification."""

    name: str
    description: str
    args_model: type[BaseModel]
    executor: Callable[[Session, Any, RetrievalAccumulator], dict[str, Any]]


ALLOWED_TOOLS: dict[str, ToolDefinition] = {
    "search_facilities": ToolDefinition(
        name="search_facilities",
        description="Search empaneled Madhya Pradesh hospitals by name, district, type, empanelment scheme, or specialty codes.",
        args_model=SearchFacilitiesArgs,
        executor=_exec_search_facilities,
    ),
    "search_professionals": ToolDefinition(
        name="search_professionals",
        description="Search ABDM healthcare professionals by name, category, or registering council.",
        args_model=SearchProfessionalsArgs,
        executor=_exec_search_professionals,
    ),
    "search_services": ToolDefinition(
        name="search_services",
        description="Search the diagnostic Laboratory/Radiology medical services catalog.",
        args_model=SearchServicesArgs,
        executor=_exec_search_services,
    ),
    "search_diagnostic_prices": ToolDefinition(
        name="search_diagnostic_prices",
        description="Search diagnostic reference standard rates by test name, type, or category.",
        args_model=SearchDiagnosticPricesArgs,
        executor=_exec_search_diagnostic_prices,
    ),
    "search_procedure_prices": ToolDefinition(
        name="search_procedure_prices",
        description="Search CGHS Bhopal reference procedure prices (NABH and Non-NABH rates) by procedure name or section.",
        args_model=SearchProcedurePricesArgs,
        executor=_exec_search_procedure_prices,
    ),
    "search_medicines": ToolDefinition(
        name="search_medicines",
        description="Search PMBI Jan Aushadhi generic medicine reference MRPs and unit sizes.",
        args_model=SearchMedicinesArgs,
        executor=_exec_search_medicines,
    ),
    "estimate_reference_cost": ToolDefinition(
        name="estimate_reference_cost",
        description="Compute itemized Decimal reference cost subtotals using database diagnostic_id, procedure_id, and drug_code identifiers.",
        args_model=EstimateReferenceCostArgs,
        executor=_exec_estimate_reference_cost,
    ),
    "compare_facilities": ToolDefinition(
        name="compare_facilities",
        description="Compare 2 to 5 facilities strictly on verified attributes using hospital_id values.",
        args_model=CompareFacilitiesArgs,
        executor=_exec_compare_facilities,
    ),
    "get_source_information": ToolDefinition(
        name="get_source_information",
        description="Retrieve provenance sources, collection/effective dates, pricing scopes, and record counts.",
        args_model=GetSourceInformationArgs,
        executor=_exec_get_source_information,
    ),
}


def execute_allowlisted_tool(
    db: Session,
    *,
    tool_name: str,
    raw_arguments: dict[str, Any] | None,
    accumulator: RetrievalAccumulator,
) -> dict[str, Any]:
    """Validate and execute one allow-listed read-only backend tool safely."""
    tool_def = ALLOWED_TOOLS.get(tool_name)
    if tool_def is None:
        accumulator.tool_executions.append(
            AssistantToolExecution(
                tool_name=tool_name,
                arguments={},
                result_count=0,
                status="validation_error",
            )
        )
        return {"error": f"Tool '{tool_name}' is not allow-listed."}

    try:
        parsed_args = tool_def.args_model.model_validate(raw_arguments or {})
    except ValidationError as exc:
        accumulator.tool_executions.append(
            AssistantToolExecution(
                tool_name=tool_name,
                arguments=dict(raw_arguments or {}),
                result_count=0,
                status="validation_error",
            )
        )
        return {"error": "Invalid tool arguments.", "details": exc.errors()}

    sanitized_args = parsed_args.model_dump(mode="json", exclude_none=True)
    try:
        result = tool_def.executor(db, parsed_args, accumulator)
    except AppException as exc:
        status_label = "not_found" if exc.status_code == 404 else "validation_error"
        accumulator.tool_executions.append(
            AssistantToolExecution(
                tool_name=tool_name,
                arguments=sanitized_args,
                result_count=0,
                status=status_label,
            )
        )
        return {"error": exc.message, "code": exc.code}

    count = int(
        result.get("returned_count")
        or result.get("requested_items_count")
        or len(result.get("facilities", []))
        or len(result.get("items", []))
        or (1 if "source_id" in result else 0)
    )
    accumulator.tool_executions.append(
        AssistantToolExecution(
            tool_name=tool_name,
            arguments=sanitized_args,
            result_count=count,
            status="ok",
        )
    )
    return result

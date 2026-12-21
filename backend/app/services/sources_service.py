"""Service layer for dataset provenance sources with single-query record counts."""

from sqlalchemy import asc, desc, func, literal, select, union_all
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import (
    Accreditation,
    DiagnosticPrice,
    Doctor,
    DoctorHospitalAffiliation,
    FacilityLocation,
    Hospital,
    MedicalService,
    MedicinePrice,
    ProcedurePrice,
    Source,
)
from app.schemas.metadata import SourceItem, SourceListResponse
from app.services.search_engine import build_search_plan, normalize_search_query


_SOURCE_CHILD_MODELS = (
    ("hospitals", Hospital),
    ("facility_locations", FacilityLocation),
    ("doctors", Doctor),
    ("doctor_hospital_affiliations", DoctorHospitalAffiliation),
    ("accreditations", Accreditation),
    ("medical_services", MedicalService),
    ("diagnostic_prices", DiagnosticPrice),
    ("procedure_prices", ProcedurePrice),
    ("medicine_prices", MedicinePrice),
)


def _fetch_counts_by_source(
    db: Session,
    source_id: str | None = None,
) -> dict[str, dict[str, int]]:
    """Aggregate child-table row counts per source_id in one UNION ALL query."""
    subqueries = []
    for table_name, model in _SOURCE_CHILD_MODELS:
        stmt = select(
            literal(table_name).label("table_name"),
            model.source_id.label("source_id"),
            func.count().label("cnt"),
        )
        if source_id is not None:
            stmt = stmt.where(model.source_id == source_id)
        stmt = stmt.group_by(model.source_id)
        subqueries.append(stmt)

    combined = union_all(*subqueries)
    rows = db.execute(combined).all()

    breakdown: dict[str, dict[str, int]] = {}
    for tbl_name, src_id, cnt in rows:
        breakdown.setdefault(src_id, {})[tbl_name] = int(cnt)
    return breakdown


def list_sources(db: Session, *, q: str | None = None) -> SourceListResponse:
    """Return provenance sources (optionally filtered by q) with dynamic record counts."""
    cleaned_q = normalize_search_query(q)
    stmt = select(Source)
    if cleaned_q is not None:
        search_plan = build_search_plan(
            db,
            query=cleaned_q,
            primary_col=Source.source_name,
            secondary_cols=(Source.source_id, Source.source_type),
            primary_fuzzy=True,
        )
        stmt = stmt.where(search_plan.where_clause).order_by(
            desc(search_plan.relevance_expr),
            asc(Source.source_id),
        )
    else:
        stmt = stmt.order_by(asc(Source.source_id))

    sources = db.execute(stmt).scalars().all()
    counts_map = _fetch_counts_by_source(db) if sources else {}

    items = []
    for src in sources:
        table_counts = counts_map.get(src.source_id, {})
        items.append(
            SourceItem(
                source_id=src.source_id,
                source_name=src.source_name,
                original_url=src.original_url,
                collection_date=src.collection_date,
                effective_date=src.effective_date,
                source_type=src.source_type,
                pricing_scope=src.pricing_scope,
                record_count=sum(table_counts.values()),
                table_counts=table_counts,
            )
        )

    return SourceListResponse(items=items, total_sources=len(items))


def get_source_detail(db: Session, source_id: str) -> SourceItem:
    """Retrieve a single source provenance entry with live record counts."""
    src = db.execute(select(Source).where(Source.source_id == source_id)).scalar_one_or_none()
    if src is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Source with id '{source_id}' was not found.",
        )

    counts_map = _fetch_counts_by_source(db, source_id=source_id)
    table_counts = counts_map.get(src.source_id, {})
    return SourceItem(
        source_id=src.source_id,
        source_name=src.source_name,
        original_url=src.original_url,
        collection_date=src.collection_date,
        effective_date=src.effective_date,
        source_type=src.source_type,
        pricing_scope=src.pricing_scope,
        record_count=sum(table_counts.values()),
        table_counts=table_counts,
    )

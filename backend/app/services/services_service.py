"""Service layer for laboratory and radiology medical service discovery."""

from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import DiagnosticPrice, MedicalService, Source
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.schemas.service import (
    EmbeddedDiagnosticPrice,
    MedicalServiceDetail,
    MedicalServiceListItem,
)
from app.services.search_engine import build_search_plan, normalize_search_query
from app.utils.pagination import build_pagination_meta
from app.utils.provenance import normalize_currency, to_source_summary


SERVICE_SORT_COLUMNS = {
    "service_id": MedicalService.service_id,
    "service_name": MedicalService.service_name,
}


def _to_embedded_diag(diag: DiagnosticPrice | None) -> EmbeddedDiagnosticPrice | None:
    if diag is None:
        return None
    return EmbeddedDiagnosticPrice(
        diagnostic_id=diag.diagnostic_id,
        price=float(diag.price) if diag.price is not None else None,
        currency=normalize_currency(diag.currency),
        price_type=diag.price_type,
        is_price_missing=diag.is_price_missing,
        price_status="not_listed" if diag.is_price_missing else "available",
        remarks=diag.remarks,
        effective_date=diag.effective_date,
    )


def list_services(
    db: Session,
    *,
    q: str | None = None,
    service_type: str | None = None,
    category: str | None = None,
    sort_by: str | None = None,
    sort_order: str = "asc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[MedicalServiceListItem]:
    """Query paginated medical services joined 1:1 with reference diagnostic prices."""
    filters = []
    cleaned_q = normalize_search_query(q)
    search_plan = None
    if cleaned_q is not None:
        search_plan = build_search_plan(
            db,
            query=cleaned_q,
            primary_col=MedicalService.service_name,
            secondary_cols=(
                MedicalService.service_type,
                MedicalService.category,
                MedicalService.patient_guide,
            ),
            primary_fuzzy=True,
        )
        filters.append(search_plan.where_clause)

    if service_type and service_type.strip():
        filters.append(func.lower(MedicalService.service_type) == service_type.strip().lower())
    if category and category.strip():
        filters.append(func.lower(MedicalService.category) == category.strip().lower())

    total_items = int(
        db.execute(select(func.count(MedicalService.service_id)).where(*filters)).scalar_one()
    )

    if sort_by is None or sort_by == "relevance":
        if search_plan is not None:
            order_clauses = [
                desc(search_plan.relevance_expr),
                asc(MedicalService.service_name),
                asc(MedicalService.service_id),
            ]
        else:
            order_fn = asc if sort_order == "asc" else desc
            order_clauses = [order_fn(MedicalService.service_id)]
    else:
        sort_col = SERVICE_SORT_COLUMNS[sort_by]
        primary_order = asc(sort_col) if sort_order == "asc" else desc(sort_col)
        order_clauses = [primary_order]
        if search_plan is not None:
            order_clauses.append(desc(search_plan.relevance_expr))
        if sort_col is not MedicalService.service_id:
            order_clauses.append(asc(MedicalService.service_id))

    rows = db.execute(
        select(MedicalService, DiagnosticPrice)
        .outerjoin(DiagnosticPrice, MedicalService.service_id == DiagnosticPrice.service_id)
        .where(*filters)
        .order_by(*order_clauses)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()

    source_ids: set[str] = set()
    items: list[MedicalServiceListItem] = []
    for svc, diag in rows:
        source_ids.add(svc.source_id)
        items.append(
            MedicalServiceListItem(
                service_id=svc.service_id,
                service_type=svc.service_type,
                category=svc.category,
                service_name=svc.service_name,
                patient_guide=svc.patient_guide,
                diagnostic_price=_to_embedded_diag(diag),
                source_id=svc.source_id,
            )
        )

    return PaginatedResponse[MedicalServiceListItem](
        items=items,
        pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total_items),
        meta=ResponseMeta(source_ids=sorted(source_ids)),
    )


def get_service_detail(db: Session, service_id: str) -> MedicalServiceDetail:
    """Retrieve a single medical service with embedded reference price and source."""
    row = db.execute(
        select(MedicalService, DiagnosticPrice, Source)
        .outerjoin(DiagnosticPrice, MedicalService.service_id == DiagnosticPrice.service_id)
        .join(Source, MedicalService.source_id == Source.source_id)
        .where(MedicalService.service_id == service_id)
    ).first()

    if row is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Medical service with id '{service_id}' was not found.",
        )

    svc, diag, src = row
    return MedicalServiceDetail(
        service_id=svc.service_id,
        service_type=svc.service_type,
        category=svc.category,
        service_name=svc.service_name,
        patient_guide=svc.patient_guide,
        diagnostic_price=_to_embedded_diag(diag),
        source=to_source_summary(src),
    )

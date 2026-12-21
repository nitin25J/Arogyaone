"""Service layer for diagnostic reference standard prices."""

from decimal import Decimal

from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import DiagnosticPrice, MedicalService, Source
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.schemas.pricing import DiagnosticPriceDetail, DiagnosticPriceItem
from app.services.search_engine import build_search_plan, normalize_search_query
from app.utils.pagination import build_pagination_meta
from app.utils.provenance import normalize_currency, resolve_pricing_scope, to_source_summary


DIAGNOSTIC_SORT_COLUMNS = {
    "diagnostic_id": DiagnosticPrice.diagnostic_id,
    "price": DiagnosticPrice.price,
    "service_name": MedicalService.service_name,
}


def _to_diag_item(
    diag: DiagnosticPrice,
    svc: MedicalService,
    src: Source | None = None,
) -> DiagnosticPriceItem:
    price_scope, scope_status = resolve_pricing_scope(src)
    return DiagnosticPriceItem(
        diagnostic_id=diag.diagnostic_id,
        service_id=diag.service_id,
        service_name=svc.service_name,
        service_type=svc.service_type,
        category=svc.category,
        patient_guide=svc.patient_guide,
        price=float(diag.price) if diag.price is not None else None,
        currency=normalize_currency(diag.currency),
        price_type=diag.price_type,
        price_scope=price_scope,
        pricing_scope_status=scope_status,
        is_price_missing=diag.is_price_missing,
        price_status="not_listed" if diag.is_price_missing else "available",
        remarks=diag.remarks,
        effective_date=diag.effective_date,
        source_id=diag.source_id,
    )


def list_diagnostic_prices(
    db: Session,
    *,
    q: str | None = None,
    service_type: str | None = None,
    category: str | None = None,
    price_min: Decimal | None = None,
    price_max: Decimal | None = None,
    exclude_missing_price: bool = False,
    sort_by: str | None = None,
    sort_order: str = "asc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[DiagnosticPriceItem]:
    """Query paginated reference diagnostic prices joined with medical_services."""
    if price_min is not None and price_max is not None and price_min > price_max:
        raise AppException(
            status_code=400,
            code="BAD_REQUEST",
            message="price_min cannot exceed price_max.",
        )

    filters = []
    cleaned_q = normalize_search_query(q)
    search_plan = None
    if cleaned_q is not None:
        search_plan = build_search_plan(
            db,
            query=cleaned_q,
            primary_col=MedicalService.service_name,
            secondary_cols=(MedicalService.service_type, MedicalService.category),
            primary_fuzzy=True,
        )
        filters.append(search_plan.where_clause)

    if service_type and service_type.strip():
        filters.append(func.lower(MedicalService.service_type) == service_type.strip().lower())
    if category and category.strip():
        filters.append(func.lower(MedicalService.category) == category.strip().lower())
    if exclude_missing_price:
        filters.append(DiagnosticPrice.is_price_missing.is_(False))
    if price_min is not None:
        filters.append(DiagnosticPrice.price.is_not(None))
        filters.append(DiagnosticPrice.price >= price_min)
    if price_max is not None:
        filters.append(DiagnosticPrice.price.is_not(None))
        filters.append(DiagnosticPrice.price <= price_max)

    total_items = int(
        db.execute(
            select(func.count(DiagnosticPrice.diagnostic_id))
            .join(MedicalService, DiagnosticPrice.service_id == MedicalService.service_id)
            .where(*filters)
        ).scalar_one()
    )

    if sort_by is None or sort_by == "relevance":
        if search_plan is not None:
            order_clauses = [
                desc(search_plan.relevance_expr),
                asc(MedicalService.service_name),
                asc(DiagnosticPrice.diagnostic_id),
            ]
        else:
            order_fn = asc if sort_order == "asc" else desc
            order_clauses = [order_fn(DiagnosticPrice.diagnostic_id)]
    else:
        sort_col = DIAGNOSTIC_SORT_COLUMNS[sort_by]
        primary_order = (
            asc(sort_col).nullslast() if sort_order == "asc" else desc(sort_col).nullslast()
        )
        order_clauses = [primary_order]
        if search_plan is not None:
            order_clauses.append(desc(search_plan.relevance_expr))
        if sort_col is not DiagnosticPrice.diagnostic_id:
            order_clauses.append(asc(DiagnosticPrice.diagnostic_id))

    rows = db.execute(
        select(DiagnosticPrice, MedicalService, Source)
        .join(MedicalService, DiagnosticPrice.service_id == MedicalService.service_id)
        .outerjoin(Source, DiagnosticPrice.source_id == Source.source_id)
        .where(*filters)
        .order_by(*order_clauses)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()

    items = [_to_diag_item(diag, svc, src) for diag, svc, src in rows]
    source_ids = sorted({diag.source_id for diag, _, _ in rows})

    return PaginatedResponse[DiagnosticPriceItem](
        items=items,
        pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total_items),
        meta=ResponseMeta(source_ids=source_ids),
    )


def get_diagnostic_price_detail(db: Session, diagnostic_id: str) -> DiagnosticPriceDetail:
    """Retrieve a single diagnostic reference price by diagnostic_id."""
    row = db.execute(
        select(DiagnosticPrice, MedicalService, Source)
        .join(MedicalService, DiagnosticPrice.service_id == MedicalService.service_id)
        .join(Source, DiagnosticPrice.source_id == Source.source_id)
        .where(DiagnosticPrice.diagnostic_id == diagnostic_id)
    ).first()

    if row is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Diagnostic price with id '{diagnostic_id}' was not found.",
        )

    diag, svc, src = row
    base_item = _to_diag_item(diag, svc, src)
    return DiagnosticPriceDetail(
        **base_item.model_dump(),
        source=to_source_summary(src),
    )

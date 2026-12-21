"""Service layer for CGHS Bhopal reference procedure prices."""

from decimal import Decimal

from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import ProcedurePrice, Source
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.schemas.pricing import ProcedurePriceDetail, ProcedurePriceItem
from app.services.search_engine import build_search_plan, normalize_search_query
from app.utils.pagination import build_pagination_meta
from app.utils.provenance import normalize_currency, resolve_pricing_scope, to_source_summary
from app.utils.search import escape_like


PROCEDURE_SORT_COLUMNS = {
    "cghs_sr_no": ProcedurePrice.cghs_sr_no,
    "non_nabh_rate": ProcedurePrice.non_nabh_rate,
    "nabh_rate": ProcedurePrice.nabh_rate,
    "procedure_name": ProcedurePrice.procedure_name,
}


def _to_procedure_item(
    proc: ProcedurePrice,
    src: Source | None = None,
) -> ProcedurePriceItem:
    tariff_scope, scope_status = resolve_pricing_scope(src)
    return ProcedurePriceItem(
        procedure_id=proc.procedure_id,
        cghs_sr_no=proc.cghs_sr_no,
        procedure_name=proc.procedure_name,
        section=proc.section,
        non_nabh_rate=float(proc.non_nabh_rate) if proc.non_nabh_rate is not None else None,
        nabh_rate=float(proc.nabh_rate) if proc.nabh_rate is not None else None,
        currency=normalize_currency(proc.currency),
        remarks=proc.remarks,
        is_deleted_or_cross_ref=proc.is_deleted_or_cross_ref,
        reference_classification=proc.reference_classification,
        tariff_scope=tariff_scope,
        pricing_scope_status=scope_status,
        source_id=proc.source_id,
    )


def list_procedure_prices(
    db: Session,
    *,
    q: str | None = None,
    section: str | None = None,
    include_deleted: bool = False,
    non_nabh_max: Decimal | None = None,
    nabh_max: Decimal | None = None,
    sort_by: str | None = None,
    sort_order: str = "asc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[ProcedurePriceItem]:
    """Query paginated CGHS Bhopal procedure reference tariffs."""
    filters = []
    if not include_deleted:
        filters.append(ProcedurePrice.is_deleted_or_cross_ref.is_(False))

    cleaned_q = normalize_search_query(q)
    search_plan = None
    if cleaned_q is not None:
        search_plan = build_search_plan(
            db,
            query=cleaned_q,
            primary_col=ProcedurePrice.procedure_name,
            secondary_cols=(ProcedurePrice.section,),
            primary_fuzzy=True,
            secondary_fuzzy_cols=(ProcedurePrice.section,),
        )
        filters.append(search_plan.where_clause)

    if section and section.strip():
        pattern = f"%{escape_like(section)}%"
        filters.append(ProcedurePrice.section.ilike(pattern, escape="\\"))
    if non_nabh_max is not None:
        filters.append(ProcedurePrice.non_nabh_rate.is_not(None))
        filters.append(ProcedurePrice.non_nabh_rate <= non_nabh_max)
    if nabh_max is not None:
        filters.append(ProcedurePrice.nabh_rate.is_not(None))
        filters.append(ProcedurePrice.nabh_rate <= nabh_max)

    total_items = int(
        db.execute(
            select(func.count(ProcedurePrice.procedure_id)).where(*filters)
        ).scalar_one()
    )

    if sort_by is None or sort_by == "relevance":
        if search_plan is not None:
            order_clauses = [
                desc(search_plan.relevance_expr),
                asc(ProcedurePrice.procedure_name),
                asc(ProcedurePrice.cghs_sr_no),
            ]
        else:
            order_fn = asc if sort_order == "asc" else desc
            order_clauses = [order_fn(ProcedurePrice.cghs_sr_no)]
    else:
        sort_col = PROCEDURE_SORT_COLUMNS[sort_by]
        primary_order = (
            asc(sort_col).nullslast() if sort_order == "asc" else desc(sort_col).nullslast()
        )
        order_clauses = [primary_order]
        if search_plan is not None:
            order_clauses.append(desc(search_plan.relevance_expr))
        if sort_col is not ProcedurePrice.cghs_sr_no:
            order_clauses.append(asc(ProcedurePrice.cghs_sr_no))

    rows = db.execute(
        select(ProcedurePrice, Source)
        .outerjoin(Source, ProcedurePrice.source_id == Source.source_id)
        .where(*filters)
        .order_by(*order_clauses)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()

    items = [_to_procedure_item(proc, src) for proc, src in rows]
    source_ids = sorted({proc.source_id for proc, _ in rows})

    return PaginatedResponse[ProcedurePriceItem](
        items=items,
        pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total_items),
        meta=ResponseMeta(source_ids=source_ids),
    )


def get_procedure_price_detail(db: Session, procedure_id: str) -> ProcedurePriceDetail:
    """Retrieve a single CGHS procedure reference tariff by procedure_id."""
    row = db.execute(
        select(ProcedurePrice, Source)
        .join(Source, ProcedurePrice.source_id == Source.source_id)
        .where(ProcedurePrice.procedure_id == procedure_id)
    ).first()

    if row is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Procedure price with id '{procedure_id}' was not found.",
        )

    proc, src = row
    base_item = _to_procedure_item(proc, src)
    return ProcedurePriceDetail(
        **base_item.model_dump(),
        source=to_source_summary(src),
    )

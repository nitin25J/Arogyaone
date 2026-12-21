"""Service layer for PMBI generic medicine MRP search."""

from decimal import Decimal

from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import MedicinePrice, Source
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.schemas.pricing import MedicinePriceDetail, MedicinePriceItem
from app.services.search_engine import build_search_plan, normalize_search_query
from app.utils.pagination import build_pagination_meta
from app.utils.provenance import normalize_currency, resolve_pricing_scope, to_source_summary


ZERO_MRP_NOTICE = "MRP not published in source; does not mean the medicine is free."

MEDICINE_SORT_COLUMNS = {
    "source_sr_no": MedicinePrice.source_sr_no,
    "mrp": MedicinePrice.mrp,
    "generic_name": MedicinePrice.generic_name,
    "drug_code": MedicinePrice.drug_code,
}


def _to_medicine_item(
    med: MedicinePrice,
    src: Source | None = None,
) -> MedicinePriceItem:
    pricing_scope, scope_status = resolve_pricing_scope(src)
    return MedicinePriceItem(
        drug_code=med.drug_code,
        source_sr_no=med.source_sr_no,
        generic_name=med.generic_name,
        unit_size=med.unit_size,
        mrp=float(med.mrp),
        currency=normalize_currency(med.currency),
        is_zero_mrp=med.is_zero_mrp,
        mrp_status="not_published_zero_mrp" if med.is_zero_mrp else "available",
        mrp_notice=ZERO_MRP_NOTICE if med.is_zero_mrp else None,
        price_classification=med.price_classification,
        pricing_scope=pricing_scope,
        pricing_scope_status=scope_status,
        source_id=med.source_id,
    )


def list_medicines(
    db: Session,
    *,
    q: str | None = None,
    exclude_zero_mrp: bool = False,
    mrp_min: Decimal | None = None,
    mrp_max: Decimal | None = None,
    sort_by: str | None = None,
    sort_order: str = "asc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[MedicinePriceItem]:
    """Query paginated PMBI reference medicine MRPs."""
    if mrp_min is not None and mrp_max is not None and mrp_min > mrp_max:
        raise AppException(
            status_code=400,
            code="BAD_REQUEST",
            message="mrp_min cannot exceed mrp_max.",
        )

    filters = []
    cleaned_q = normalize_search_query(q)
    search_plan = None
    if cleaned_q is not None:
        search_plan = build_search_plan(
            db,
            query=cleaned_q,
            primary_col=MedicinePrice.generic_name,
            secondary_cols=(MedicinePrice.unit_size,),
            primary_fuzzy=True,
            secondary_fuzzy_cols=(MedicinePrice.unit_size,),
        )
        filters.append(search_plan.where_clause)

    if exclude_zero_mrp:
        filters.append(MedicinePrice.is_zero_mrp.is_(False))
    if mrp_min is not None:
        filters.append(MedicinePrice.mrp >= mrp_min)
    if mrp_max is not None:
        filters.append(MedicinePrice.mrp <= mrp_max)

    total_items = int(
        db.execute(
            select(func.count(MedicinePrice.drug_code)).where(*filters)
        ).scalar_one()
    )

    if sort_by is None or sort_by == "relevance":
        if search_plan is not None:
            order_clauses = [
                desc(search_plan.relevance_expr),
                asc(MedicinePrice.generic_name),
                asc(MedicinePrice.drug_code),
            ]
        else:
            order_fn = asc if sort_order == "asc" else desc
            order_clauses = [order_fn(MedicinePrice.source_sr_no), asc(MedicinePrice.drug_code)]
    else:
        sort_col = MEDICINE_SORT_COLUMNS[sort_by]
        primary_order = asc(sort_col) if sort_order == "asc" else desc(sort_col)
        order_clauses = [primary_order]
        if search_plan is not None:
            order_clauses.append(desc(search_plan.relevance_expr))
        if sort_col is not MedicinePrice.drug_code:
            order_clauses.append(asc(MedicinePrice.drug_code))

    rows = db.execute(
        select(MedicinePrice, Source)
        .outerjoin(Source, MedicinePrice.source_id == Source.source_id)
        .where(*filters)
        .order_by(*order_clauses)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()

    items = [_to_medicine_item(med, src) for med, src in rows]
    source_ids = sorted({med.source_id for med, _ in rows})

    return PaginatedResponse[MedicinePriceItem](
        items=items,
        pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total_items),
        meta=ResponseMeta(source_ids=source_ids),
    )


def get_medicine_detail(db: Session, drug_code: int) -> MedicinePriceDetail:
    """Retrieve a single PMBI medicine reference price by integer drug_code."""
    row = db.execute(
        select(MedicinePrice, Source)
        .join(Source, MedicinePrice.source_id == Source.source_id)
        .where(MedicinePrice.drug_code == drug_code)
    ).first()

    if row is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Medicine with drug_code '{drug_code}' was not found.",
        )

    med, src = row
    base_item = _to_medicine_item(med, src)
    return MedicinePriceDetail(
        **base_item.model_dump(),
        source=to_source_summary(src),
    )

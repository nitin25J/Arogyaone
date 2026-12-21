"""CGHS Bhopal reference procedure price endpoints."""

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.pricing import ProcedurePriceDetail, ProcedurePriceItem
from app.services import procedure_prices_service


router = APIRouter()


@router.get(
    "",
    response_model=PaginatedResponse[ProcedurePriceItem],
    summary="List CGHS reference procedure prices",
    description=(
        "Query CGHS Bhopal reference rates (NABH and Non-NABH). "
        "Deleted/cross-referenced procedures are excluded by default."
    ),
)
def list_procedure_prices(
    q: str | None = Query(default=None, max_length=100, description="Procedure name search"),
    section: str | None = Query(default=None, max_length=200, description="CGHS section filter"),
    include_deleted: bool = Query(
        default=False,
        description="Include deleted or cross-referenced CGHS entries with NULL rates",
    ),
    non_nabh_max: Decimal | None = Query(
        default=None,
        ge=0,
        description="Maximum Non-NABH CGHS reference rate in INR",
    ),
    nabh_max: Decimal | None = Query(
        default=None,
        ge=0,
        description="Maximum NABH CGHS reference rate in INR",
    ),
    sort_by: Literal[
        "relevance", "cghs_sr_no", "non_nabh_rate", "nabh_rate", "procedure_name"
    ] | None = Query(
        default=None,
        description="Allowed sort field (defaults to relevance when q is provided, else cghs_sr_no)",
    ),
    sort_order: Literal["asc", "desc"] = Query(default="asc", description="Sort direction"),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page (max 100)"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProcedurePriceItem]:
    """Return paginated CGHS reference procedure prices from PostgreSQL."""
    return procedure_prices_service.list_procedure_prices(
        db,
        q=q,
        section=section,
        include_deleted=include_deleted,
        non_nabh_max=non_nabh_max,
        nabh_max=nabh_max,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{procedure_id}",
    response_model=ProcedurePriceDetail,
    summary="Get CGHS procedure price detail",
    description="Retrieve a single CGHS Bhopal reference procedure tariff with provenance.",
    responses={404: {"model": ErrorResponse, "description": "Procedure price not found"}},
)
def get_procedure_price_detail(
    procedure_id: str,
    db: Session = Depends(get_db),
) -> ProcedurePriceDetail:
    """Return a single CGHS procedure reference tariff by procedure_id."""
    return procedure_prices_service.get_procedure_price_detail(
        db,
        procedure_id=procedure_id,
    )

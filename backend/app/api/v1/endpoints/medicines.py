"""PMBI generic medicine MRP search endpoints."""

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.pricing import MedicinePriceDetail, MedicinePriceItem
from app.services import medicines_service


router = APIRouter()


@router.get(
    "",
    response_model=PaginatedResponse[MedicinePriceItem],
    summary="Search PMBI reference medicines",
    description=(
        "Search PMBI generic medicines and reference MRPs. Zero-MRP records carry "
        "is_zero_mrp=true and an explicit notice that they are not free medicines."
    ),
    responses={400: {"model": ErrorResponse, "description": "Invalid MRP range"}},
)
def list_medicines(
    q: str | None = Query(default=None, max_length=100, description="Generic name search"),
    exclude_zero_mrp: bool = Query(
        default=False,
        description="Exclude products whose MRP is 0.00 in source data",
    ),
    mrp_min: Decimal | None = Query(default=None, ge=0, description="Minimum MRP in INR"),
    mrp_max: Decimal | None = Query(default=None, ge=0, description="Maximum MRP in INR"),
    sort_by: Literal["relevance", "source_sr_no", "mrp", "generic_name", "drug_code"] | None = Query(
        default=None,
        description="Allowed sort field (defaults to relevance when q is provided, else source_sr_no)",
    ),
    sort_order: Literal["asc", "desc"] = Query(default="asc", description="Sort direction"),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page (max 100)"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[MedicinePriceItem]:
    """Return paginated PMBI medicine reference MRPs from PostgreSQL."""
    return medicines_service.list_medicines(
        db,
        q=q,
        exclude_zero_mrp=exclude_zero_mrp,
        mrp_min=mrp_min,
        mrp_max=mrp_max,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{drug_code}",
    response_model=MedicinePriceDetail,
    summary="Get medicine detail",
    description="Retrieve a single PMBI medicine record by integer drug_code.",
    responses={404: {"model": ErrorResponse, "description": "Medicine not found"}},
)
def get_medicine_detail(
    drug_code: int,
    db: Session = Depends(get_db),
) -> MedicinePriceDetail:
    """Return a single PMBI medicine reference record by drug_code."""
    return medicines_service.get_medicine_detail(db, drug_code=drug_code)

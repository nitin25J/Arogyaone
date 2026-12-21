"""Diagnostic reference price endpoints."""

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.pricing import DiagnosticPriceDetail, DiagnosticPriceItem
from app.services import diagnostic_prices_service


router = APIRouter()


@router.get(
    "",
    response_model=PaginatedResponse[DiagnosticPriceItem],
    summary="List diagnostic reference prices",
    description=(
        "Query reference standard diagnostic rates joined with medical services. "
        "Missing prices remain NULL (never 0)."
    ),
    responses={400: {"model": ErrorResponse, "description": "Invalid price range"}},
)
def list_diagnostic_prices(
    q: str | None = Query(default=None, max_length=100, description="Search service name"),
    service_type: str | None = Query(
        default=None,
        max_length=64,
        description="Service type (Laboratory or Radiology)",
    ),
    category: str | None = Query(default=None, max_length=100, description="Service category"),
    price_min: Decimal | None = Query(default=None, ge=0, description="Minimum price in INR"),
    price_max: Decimal | None = Query(default=None, ge=0, description="Maximum price in INR"),
    exclude_missing_price: bool = Query(
        default=False,
        description="Exclude records where price is NULL",
    ),
    sort_by: Literal["relevance", "diagnostic_id", "price", "service_name"] | None = Query(
        default=None,
        description="Allowed sort field (defaults to relevance when q is provided, else diagnostic_id)",
    ),
    sort_order: Literal["asc", "desc"] = Query(default="asc", description="Sort direction"),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page (max 100)"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DiagnosticPriceItem]:
    """Return paginated diagnostic reference prices from PostgreSQL."""
    return diagnostic_prices_service.list_diagnostic_prices(
        db,
        q=q,
        service_type=service_type,
        category=category,
        price_min=price_min,
        price_max=price_max,
        exclude_missing_price=exclude_missing_price,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{diagnostic_id}",
    response_model=DiagnosticPriceDetail,
    summary="Get diagnostic reference price detail",
    description="Retrieve a single diagnostic reference price record with source provenance.",
    responses={404: {"model": ErrorResponse, "description": "Diagnostic price not found"}},
)
def get_diagnostic_price_detail(
    diagnostic_id: str,
    db: Session = Depends(get_db),
) -> DiagnosticPriceDetail:
    """Return a single diagnostic reference price by diagnostic_id."""
    return diagnostic_prices_service.get_diagnostic_price_detail(
        db,
        diagnostic_id=diagnostic_id,
    )

"""Hospital facility discovery endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.facility import (
    FacilityDetail,
    FacilityFacetsResponse,
    FacilityListItem,
)
from app.services import facilities_service


router = APIRouter()


@router.get(
    "",
    response_model=PaginatedResponse[FacilityListItem],
    summary="List empaneled healthcare facilities",
    description=(
        "Search and filter Madhya Pradesh empaneled hospitals joined with "
        "facility_locations. Missing address/coordinate fields remain NULL."
    ),
)
def list_facilities(
    q: str | None = Query(default=None, max_length=100, description="Hospital name search"),
    district: str | None = Query(default=None, max_length=100, description="District filter"),
    state: str | None = Query(default=None, max_length=100, description="State filter"),
    hospital_type: str | None = Query(
        default=None,
        max_length=64,
        description="Facility ownership type (e.g., Public, Private(For Profit))",
    ),
    empanelment_type: str | None = Query(
        default=None,
        max_length=32,
        description="Empanelment scheme (e.g., PMJAY, Only CGHS)",
    ),
    specialty_code: list[str] | None = Query(
        default=None,
        description="Repeatable PMJAY specialty code filter (matches all supplied codes)",
    ),
    has_upgrades: bool | None = Query(
        default=None,
        description="Filter hospitals with upgraded specialities recorded",
    ),
    sort_by: Literal["relevance", "hospital_name", "district", "source_serial_no"] | None = Query(
        default=None,
        description="Allowed sort column (defaults to relevance when q is provided, else hospital_name)",
    ),
    sort_order: Literal["asc", "desc"] = Query(default="asc", description="Sort direction"),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page (max 100)"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[FacilityListItem]:
    """Return paginated hospital facilities from PostgreSQL."""
    return facilities_service.list_facilities(
        db,
        q=q,
        district=district,
        state=state,
        hospital_type=hospital_type,
        empanelment_type=empanelment_type,
        specialty_codes=specialty_code,
        has_upgrades=has_upgrades,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/facets",
    response_model=FacilityFacetsResponse,
    summary="Get facility filter facets",
    description="Return distinct districts, states, types, and specialty codes from PostgreSQL.",
)
def get_facility_facets(db: Session = Depends(get_db)) -> FacilityFacetsResponse:
    """Return dynamically derived filter facets for facility discovery."""
    return facilities_service.get_facility_facets(db)


@router.get(
    "/{hospital_id}",
    response_model=FacilityDetail,
    summary="Get facility detail",
    description="Retrieve a single empaneled hospital with provenance and empty-link flags.",
    responses={404: {"model": ErrorResponse, "description": "Facility not found"}},
)
def get_facility_detail(
    hospital_id: str,
    db: Session = Depends(get_db),
) -> FacilityDetail:
    """Return full details for a single hospital by hospital_id."""
    return facilities_service.get_facility_detail(db, hospital_id=hospital_id)

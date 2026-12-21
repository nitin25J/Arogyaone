"""ABDM healthcare professional search endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.professional import ProfessionalDetail, ProfessionalListItem
from app.services import professionals_service


router = APIRouter()


@router.get(
    "",
    response_model=PaginatedResponse[ProfessionalListItem],
    summary="Search healthcare professionals",
    description=(
        "Search ABDM-registered healthcare professionals across all categories "
        "(Allopathic, Nurse, Pharmacist, Dentist, AYUSH). Professionals are not "
        "linked to hospitals without verified affiliation records."
    ),
    responses={400: {"model": ErrorResponse, "description": "Invalid year range"}},
)
def list_professionals(
    q: str | None = Query(
        default=None,
        max_length=100,
        description="Search by professional name or registration number",
    ),
    category: str | None = Query(
        default=None,
        max_length=64,
        description="Professional category (e.g., Doctor (Allopathic), Nurse, Pharmacist)",
    ),
    registering_council: str | None = Query(
        default=None,
        max_length=160,
        description="Substring filter on registering council",
    ),
    registration_year_min: int | None = Query(
        default=None,
        ge=1900,
        le=2100,
        description="Minimum registration year",
    ),
    registration_year_max: int | None = Query(
        default=None,
        ge=1900,
        le=2100,
        description="Maximum registration year",
    ),
    sort_by: Literal["relevance", "doctor_name", "registration_year"] | None = Query(
        default=None,
        description="Allowed sort field (defaults to relevance when q is provided, else doctor_name)",
    ),
    sort_order: Literal["asc", "desc"] = Query(default="asc", description="Sort direction"),
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(default=20, ge=1, le=100, description="Items per page (max 100)"),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ProfessionalListItem]:
    """Return paginated healthcare professionals from PostgreSQL."""
    return professionals_service.list_professionals(
        db,
        q=q,
        category=category,
        registering_council=registering_council,
        registration_year_min=registration_year_min,
        registration_year_max=registration_year_max,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{doctor_id}",
    response_model=ProfessionalDetail,
    summary="Get healthcare professional detail",
    description="Retrieve a single ABDM healthcare professional record with provenance.",
    responses={404: {"model": ErrorResponse, "description": "Professional not found"}},
)
def get_professional_detail(
    doctor_id: str,
    db: Session = Depends(get_db),
) -> ProfessionalDetail:
    """Return a single healthcare professional by ABDM doctor_id."""
    return professionals_service.get_professional_detail(db, doctor_id=doctor_id)

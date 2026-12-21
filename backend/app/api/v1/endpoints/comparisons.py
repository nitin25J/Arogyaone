"""Evidence-based facility comparison endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.comparison import FacilityComparisonRequest, FacilityComparisonResponse
from app.services import comparison_service


router = APIRouter()


@router.post(
    "/facilities",
    response_model=FacilityComparisonResponse,
    summary="Compare healthcare facilities",
    description=(
        "Compare 2 to 5 empaneled facilities strictly on verified PostgreSQL attributes "
        "while exposing unavailable pricing, accreditation, affiliation, and geolocation fields."
    ),
    responses={
        400: {"model": ErrorResponse, "description": "Duplicate hospital_ids provided"},
        404: {"model": ErrorResponse, "description": "One or more hospital_ids not found"},
        422: {"model": ErrorResponse, "description": "Request validation failed"},
    },
)
def compare_facilities(
    payload: FacilityComparisonRequest,
    db: Session = Depends(get_db),
) -> FacilityComparisonResponse:
    """Compare verified profiles of 2 to 5 hospitals from PostgreSQL."""
    return comparison_service.compare_facilities(db, payload)

"""Clinical specialty navigation endpoints (fail-closed infrastructure)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.navigation import (
    SpecialtyRecommendationRequest,
    SpecialtyRecommendationResponse,
)
from app.services import navigation_service


router = APIRouter()


@router.post(
    "/specialty-recommendations",
    response_model=SpecialtyRecommendationResponse,
    summary="Request clinician-approved specialty navigation",
    description=(
        "Checks PostgreSQL for production-approved, source-verified symptom-to-specialty "
        "mappings. Returns 503 CLINICAL_ROUTING_NOT_CONFIGURED with routing_status='unavailable' "
        "until approved clinical mappings exist. Emergency classification remains disabled."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Request validation failed"},
        503: {
            "model": ErrorResponse,
            "description": "Clinical routing is unavailable (CLINICAL_ROUTING_NOT_CONFIGURED)",
        },
    },
)
def recommend_specialties(
    payload: SpecialtyRecommendationRequest,
    db: Session = Depends(get_db),
) -> SpecialtyRecommendationResponse:
    """Evaluate symptom navigation against approved clinical mappings without logging raw symptoms."""
    return navigation_service.get_specialty_recommendations(db, payload)

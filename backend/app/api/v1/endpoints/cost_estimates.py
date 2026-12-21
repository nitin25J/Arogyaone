"""Reference-based healthcare cost estimation endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.exceptions import ErrorResponse
from app.db.dependencies import get_db
from app.schemas.cost_estimate import CostEstimateRequest, CostEstimateResponse
from app.services import cost_estimation_service


router = APIRouter()


@router.post(
    "",
    response_model=CostEstimateResponse,
    summary="Compute reference-based healthcare cost estimate",
    description=(
        "Compute itemized reference costs from PostgreSQL across diagnostic reference "
        "rates, CGHS Bhopal procedure rates (NABH/Non-NABH), and PMBI generic medicine "
        "MRPs. Keeps distinct pricing frameworks separated and sets patient_payable_total "
        "to null where hospital-specific billing is unavailable."
    ),
    responses={
        404: {"model": ErrorResponse, "description": "One or more item IDs not found"},
        422: {"model": ErrorResponse, "description": "Request validation failed"},
    },
)
def create_cost_estimate(
    payload: CostEstimateRequest,
    db: Session = Depends(get_db),
) -> CostEstimateResponse:
    """Recompute reference cost estimate strictly from PostgreSQL records."""
    return cost_estimation_service.calculate_cost_estimate(db, payload)

"""Workspace-scoped personal care plan checklist endpoints (non-clinical)."""

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.core.workspace_auth import require_workspace
from app.db.dependencies import get_db
from app.models import Workspace
from app.schemas.care_plan import (
    CarePlanCreateRequest,
    CarePlanDeleteResponse,
    CarePlanListResponse,
    CarePlanOut,
    CarePlanUpdateRequest,
)
from app.services.care_plan_service import (
    create_care_plan,
    delete_care_plan,
    get_care_plan,
    list_care_plans,
    update_care_plan,
)


router = APIRouter()


@router.get(
    "",
    response_model=CarePlanListResponse,
    status_code=status.HTTP_200_OK,
    summary="List saved care plans",
    description=(
        "Returns all personal care plan checklist entries belonging to the "
        "active anonymous workspace (non-clinical organizational records)."
    ),
)
def read_care_plans(
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> CarePlanListResponse:
    """Retrieve all care plans for the verified workspace."""
    return list_care_plans(db, workspace)


@router.post(
    "",
    response_model=CarePlanOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a care plan",
    description=(
        "Creates a user-entered care plan checklist entry inside the active workspace. "
        "Rejects duplicate names (case-insensitive) within the same workspace with 409."
    ),
)
def add_care_plan(
    payload: CarePlanCreateRequest,
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> CarePlanOut:
    """Create a care plan inside the verified workspace."""
    return create_care_plan(db, workspace, payload)


@router.get(
    "/{plan_id}",
    response_model=CarePlanOut,
    status_code=status.HTTP_200_OK,
    summary="Get a single care plan",
    description="Returns one care plan scoped to the active workspace, or 404 otherwise.",
)
def read_care_plan_detail(
    plan_id: str = Path(..., min_length=1, max_length=64),
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> CarePlanOut:
    """Retrieve a single care plan in the verified workspace."""
    return get_care_plan(db, workspace, plan_id)


@router.patch(
    "/{plan_id}",
    response_model=CarePlanOut,
    status_code=status.HTTP_200_OK,
    summary="Update a care plan",
    description=(
        "Renames or updates completion status (in_progress | completed) of a care plan "
        "scoped to the active workspace. Returns 404 for unknown or cross-workspace IDs."
    ),
)
def edit_care_plan(
    payload: CarePlanUpdateRequest,
    plan_id: str = Path(..., min_length=1, max_length=64),
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> CarePlanOut:
    """Partially update a care plan in the verified workspace."""
    return update_care_plan(db, workspace, plan_id, payload)


@router.delete(
    "/{plan_id}",
    response_model=CarePlanDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete a care plan",
    description=(
        "Deletes a care plan scoped to the active workspace. "
        "Returns 404 for unknown or cross-workspace IDs."
    ),
)
def remove_care_plan(
    plan_id: str = Path(..., min_length=1, max_length=64),
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> CarePlanDeleteResponse:
    """Delete a care plan from the verified workspace."""
    return delete_care_plan(db, workspace, plan_id)

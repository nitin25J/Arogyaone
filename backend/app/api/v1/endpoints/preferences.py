"""Workspace-scoped preferences endpoints backed by database geography validation."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.workspace_auth import require_workspace
from app.db.dependencies import get_db
from app.models import Workspace
from app.schemas.workspace import (
    WorkspacePreferencesResponse,
    WorkspacePreferencesUpdateRequest,
)
from app.services.preferences_service import get_preferences, upsert_preferences


router = APIRouter()


@router.get(
    "",
    response_model=WorkspacePreferencesResponse,
    status_code=status.HTTP_200_OK,
    summary="Get saved workspace preferences",
    description=(
        "Returns persisted preferences for the active anonymous workspace. "
        "When not yet configured, returns configured=false with null fields instead of defaults."
    ),
)
def read_workspace_preferences(
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> WorkspacePreferencesResponse:
    """Retrieve preferences for the verified workspace."""
    return get_preferences(db, workspace)


@router.put(
    "",
    response_model=WorkspacePreferencesResponse,
    status_code=status.HTTP_200_OK,
    summary="Create or update workspace preferences",
    description=(
        "Saves workspace state, district (validated against available facilities), "
        "budget preference range, planning scope, and priorities."
    ),
)
def save_workspace_preferences(
    payload: WorkspacePreferencesUpdateRequest,
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> WorkspacePreferencesResponse:
    """Create or update preferences for the verified workspace."""
    return upsert_preferences(db, workspace, payload)

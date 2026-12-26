"""Anonymous workspace lifecycle endpoints (no login, signup, or JWT)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.workspace_auth import require_workspace
from app.db.dependencies import get_db
from app.models import Workspace
from app.schemas.workspace import (
    WorkspaceCreateResponse,
    WorkspaceCurrentResponse,
    WorkspaceRevokeResponse,
)
from app.services.workspace_service import (
    create_workspace,
    get_workspace_summary,
    revoke_workspace,
)


router = APIRouter()


@router.post(
    "",
    response_model=WorkspaceCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an anonymous planning workspace",
    description=(
        "Creates an anonymous workspace and returns its X-Workspace-Token once. "
        "Only a SHA-256 hash of the token is stored server-side."
    ),
)
def create_anonymous_workspace(
    db: Session = Depends(get_db),
) -> WorkspaceCreateResponse:
    """Create a new anonymous workspace and issue its one-time token."""
    return create_workspace(db)


@router.get(
    "/current",
    response_model=WorkspaceCurrentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get active anonymous workspace metadata",
    description="Validates X-Workspace-Token and returns non-sensitive workspace metadata.",
)
def read_current_workspace(
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> WorkspaceCurrentResponse:
    """Return metadata for the active workspace identified by X-Workspace-Token."""
    return get_workspace_summary(db, workspace)


@router.post(
    "/current/revoke",
    response_model=WorkspaceRevokeResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke the active anonymous workspace token",
    description=(
        "Permanently revokes the supplied X-Workspace-Token so it can no longer "
        "read or modify workspace preferences, budgets, or planned expenses."
    ),
)
def revoke_current_workspace(
    workspace: Workspace = Depends(require_workspace),
    db: Session = Depends(get_db),
) -> WorkspaceRevokeResponse:
    """Revoke the verified active workspace token."""
    return revoke_workspace(db, workspace)

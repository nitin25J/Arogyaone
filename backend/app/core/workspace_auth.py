"""FastAPI dependency enforcing anonymous X-Workspace-Token ownership."""

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.db.dependencies import get_db
from app.models import Workspace
from app.services.workspace_service import verify_workspace_token


def require_workspace(
    x_workspace_token: str | None = Header(default=None, alias="X-Workspace-Token"),
    db: Session = Depends(get_db),
) -> Workspace:
    """Validate X-Workspace-Token against stored SHA-256 hash and return active Workspace."""
    return verify_workspace_token(db, x_workspace_token)

"""Anonymous workspace lifecycle, CSPRNG token hashing, and ownership verification."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import AppException
from app.models import BudgetPlan, PlannedExpense, Workspace, WorkspacePreference
from app.schemas.workspace import (
    WorkspaceCreateResponse,
    WorkspaceCurrentResponse,
    WorkspaceRevokeResponse,
)


WORKSPACE_TOKEN_PREFIX = "awt_"
STORAGE_NOTICE = (
    "This anonymous workspace token is shown only once and is stored in your browser. "
    "Clearing browser storage prevents recovery of this anonymous workspace."
)


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize SQLite naive datetimes back to UTC for safe comparison."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def hash_workspace_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of an anonymous workspace token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_workspace(
    db: Session,
    *,
    settings: Settings | None = None,
) -> WorkspaceCreateResponse:
    """Create a new anonymous workspace storing only its cryptographic token hash."""
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=cfg.workspace_token_ttl_days)
    raw_token = f"{WORKSPACE_TOKEN_PREFIX}{secrets.token_urlsafe(32)}"
    workspace_id = f"ws_{uuid.uuid4().hex}"

    workspace = Workspace(
        workspace_id=workspace_id,
        token_hash=hash_workspace_token(raw_token),
        workspace_status="active",
        created_at=now,
        updated_at=now,
        last_accessed_at=now,
        expires_at=expires_at,
    )
    db.add(workspace)
    db.commit()
    db.refresh(workspace)

    return WorkspaceCreateResponse(
        workspace_id=workspace.workspace_id,
        workspace_token=raw_token,
        workspace_status="active",
        created_at=_ensure_utc(workspace.created_at),
        expires_at=_ensure_utc(workspace.expires_at),
        storage_notice=STORAGE_NOTICE,
    )


def verify_workspace_token(db: Session, raw_token: str | None) -> Workspace:
    """Authenticate an anonymous workspace strictly via hashed X-Workspace-Token."""
    if raw_token is None or not raw_token.strip():
        raise AppException(
            status_code=401,
            code="WORKSPACE_TOKEN_REQUIRED",
            message="Missing X-Workspace-Token header.",
        )

    cleaned = raw_token.strip()
    if not cleaned.startswith(WORKSPACE_TOKEN_PREFIX) or len(cleaned) < 24:
        raise AppException(
            status_code=401,
            code="INVALID_WORKSPACE_TOKEN",
            message="The supplied workspace token is invalid.",
        )

    candidate_hash = hash_workspace_token(cleaned)
    workspace = db.execute(
        select(Workspace).where(Workspace.token_hash == candidate_hash)
    ).scalar_one_or_none()

    if workspace is None or not hmac.compare_digest(workspace.token_hash, candidate_hash):
        raise AppException(
            status_code=401,
            code="INVALID_WORKSPACE_TOKEN",
            message="The supplied workspace token is invalid.",
        )

    if workspace.workspace_status == "revoked":
        raise AppException(
            status_code=401,
            code="WORKSPACE_REVOKED",
            message="This workspace token has been revoked.",
        )

    now = datetime.now(timezone.utc)
    if _ensure_utc(workspace.expires_at) <= now or workspace.workspace_status == "expired":
        if workspace.workspace_status != "expired":
            workspace.workspace_status = "expired"
            workspace.updated_at = now
            db.commit()
        raise AppException(
            status_code=401,
            code="WORKSPACE_EXPIRED",
            message="This workspace token has expired. Create a new workspace.",
        )

    workspace.last_accessed_at = now
    db.commit()
    return workspace


def get_workspace_summary(db: Session, workspace: Workspace) -> WorkspaceCurrentResponse:
    """Return non-sensitive metadata for the verified active workspace."""
    has_prefs = (
        db.execute(
            select(func.count(WorkspacePreference.preference_id)).where(
                WorkspacePreference.workspace_id == workspace.workspace_id
            )
        ).scalar_one()
        > 0
    )
    custom_limit = db.execute(
        select(BudgetPlan.budget_limit).where(
            BudgetPlan.workspace_id == workspace.workspace_id
        )
    ).scalar_one_or_none()
    expenses_count = int(
        db.execute(
            select(func.count(PlannedExpense.expense_id)).where(
                PlannedExpense.workspace_id == workspace.workspace_id
            )
        ).scalar_one()
    )

    return WorkspaceCurrentResponse(
        workspace_id=workspace.workspace_id,
        workspace_status=workspace.workspace_status,  # type: ignore[arg-type]
        created_at=_ensure_utc(workspace.created_at),
        updated_at=_ensure_utc(workspace.updated_at),
        last_accessed_at=_ensure_utc(workspace.last_accessed_at),
        expires_at=_ensure_utc(workspace.expires_at),
        has_preferences=has_prefs,
        has_custom_budget=custom_limit is not None,
        planned_expenses_count=expenses_count,
    )


def revoke_workspace(db: Session, workspace: Workspace) -> WorkspaceRevokeResponse:
    """Revoke the verified workspace token permanently."""
    now = datetime.now(timezone.utc)
    workspace.workspace_status = "revoked"
    workspace.updated_at = now
    db.commit()
    return WorkspaceRevokeResponse(
        workspace_id=workspace.workspace_id,
        workspace_status="revoked",
        message="Workspace token revoked. This workspace can no longer be accessed.",
    )

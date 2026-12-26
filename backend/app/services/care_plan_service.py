"""Service layer for workspace-scoped personal care plan checklists (non-clinical)."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

from sqlalchemy import desc, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import CarePlan, Workspace
from app.schemas.care_plan import (
    CarePlanCreateRequest,
    CarePlanDeleteResponse,
    CarePlanListResponse,
    CarePlanOut,
    CarePlanUpdateRequest,
)


CARE_PLAN_DISCLAIMER = (
    "Care plans are personal organizational checklists created by the user. "
    "They are not clinical diagnoses, treatment recommendations, or confirmed hospital bookings."
)


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize SQLite naive datetimes back to UTC for consistent ISO responses."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_out(plan: CarePlan) -> CarePlanOut:
    return CarePlanOut(
        plan_id=plan.plan_id,
        plan_name=plan.plan_name,
        status=plan.status,  # type: ignore[arg-type]
        created_at=_ensure_utc(plan.created_at),
        updated_at=_ensure_utc(plan.updated_at),
    )


def _assert_unique_plan_name(
    db: Session,
    *,
    workspace_id: str,
    plan_name: str,
    exclude_plan_id: str | None = None,
) -> None:
    """Reject case-insensitive duplicate plan names within the same workspace."""
    stmt = select(CarePlan.plan_id).where(
        CarePlan.workspace_id == workspace_id,
        func.lower(CarePlan.plan_name) == plan_name.lower(),
    )
    if exclude_plan_id is not None:
        stmt = stmt.where(CarePlan.plan_id != exclude_plan_id)
    existing = db.execute(stmt.limit(1)).scalar_one_or_none()
    if existing is not None:
        raise AppException(
            status_code=409,
            code="DUPLICATE_CARE_PLAN",
            message=f"A care plan named '{plan_name}' already exists in this workspace.",
        )


def _get_workspace_plan_or_404(
    db: Session,
    workspace: Workspace,
    plan_id: str,
) -> CarePlan:
    plan = db.execute(
        select(CarePlan).where(
            CarePlan.plan_id == plan_id,
            CarePlan.workspace_id == workspace.workspace_id,
        )
    ).scalar_one_or_none()
    if plan is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Care plan '{plan_id}' was not found.",
        )
    return plan


def list_care_plans(db: Session, workspace: Workspace) -> CarePlanListResponse:
    """List all care plans belonging strictly to the verified workspace."""
    plans = list(
        db.execute(
            select(CarePlan)
            .where(CarePlan.workspace_id == workspace.workspace_id)
            .order_by(desc(CarePlan.created_at), desc(CarePlan.plan_id))
        )
        .scalars()
        .all()
    )
    completed_count = sum(1 for p in plans if p.status == "completed")
    in_progress_count = len(plans) - completed_count
    return CarePlanListResponse(
        items=[_to_out(p) for p in plans],
        total_count=len(plans),
        completed_count=completed_count,
        in_progress_count=in_progress_count,
        disclaimer=CARE_PLAN_DISCLAIMER,
    )


def get_care_plan(
    db: Session,
    workspace: Workspace,
    plan_id: str,
) -> CarePlanOut:
    """Retrieve a single care plan strictly scoped to the verified workspace."""
    return _to_out(_get_workspace_plan_or_404(db, workspace, plan_id))


def create_care_plan(
    db: Session,
    workspace: Workspace,
    payload: CarePlanCreateRequest,
) -> CarePlanOut:
    """Persist a new care plan checklist item under the verified workspace."""
    _assert_unique_plan_name(
        db,
        workspace_id=workspace.workspace_id,
        plan_name=payload.plan_name,
    )
    now = datetime.now(timezone.utc)
    plan = CarePlan(
        plan_id=f"cp_{uuid.uuid4().hex}",
        workspace_id=workspace.workspace_id,
        plan_name=payload.plan_name,
        status="in_progress",
        created_at=now,
        updated_at=now,
    )
    db.add(plan)
    workspace.updated_at = now
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppException(
            status_code=409,
            code="DUPLICATE_CARE_PLAN",
            message=f"A care plan named '{payload.plan_name}' already exists in this workspace.",
        ) from exc
    db.refresh(plan)
    return _to_out(plan)


def update_care_plan(
    db: Session,
    workspace: Workspace,
    plan_id: str,
    payload: CarePlanUpdateRequest,
) -> CarePlanOut:
    """Rename or update completion status of a workspace-scoped care plan."""
    plan = _get_workspace_plan_or_404(db, workspace, plan_id)
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise AppException(
            status_code=422,
            code="VALIDATION_ERROR",
            message="Provide at least one field to update.",
        )

    if "plan_name" in updates and updates["plan_name"] is not None:
        _assert_unique_plan_name(
            db,
            workspace_id=workspace.workspace_id,
            plan_name=updates["plan_name"],
            exclude_plan_id=plan.plan_id,
        )
        plan.plan_name = updates["plan_name"]

    if "status" in updates and updates["status"] is not None:
        plan.status = updates["status"]

    now = datetime.now(timezone.utc)
    plan.updated_at = now
    workspace.updated_at = now
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppException(
            status_code=409,
            code="DUPLICATE_CARE_PLAN",
            message="A care plan with that name already exists in this workspace.",
        ) from exc
    db.refresh(plan)
    return _to_out(plan)


def delete_care_plan(
    db: Session,
    workspace: Workspace,
    plan_id: str,
) -> CarePlanDeleteResponse:
    """Delete a workspace-scoped care plan permanently."""
    plan = _get_workspace_plan_or_404(db, workspace, plan_id)
    db.delete(plan)
    workspace.updated_at = datetime.now(timezone.utc)
    db.commit()
    return CarePlanDeleteResponse(deleted=True, plan_id=plan_id)

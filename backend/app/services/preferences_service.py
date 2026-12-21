"""Service layer for workspace-scoped preferences validated against live DB facets."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import Hospital, Workspace, WorkspacePreference
from app.schemas.workspace import (
    BUDGET_PREFERENCE_RANGES,
    WorkspacePreferencesResponse,
    WorkspacePreferencesUpdateRequest,
)


PRIVACY_NOTICE = (
    "Preferences and planned expenses are stored under your anonymous workspace ID "
    "(protected by a hashed X-Workspace-Token, with no user account or JWT). "
    "Clearing your browser storage prevents recovery of this anonymous workspace."
)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_response(pref: WorkspacePreference | None) -> WorkspacePreferencesResponse:
    if pref is None:
        return WorkspacePreferencesResponse(
            configured=False,
            privacy_notice=PRIVACY_NOTICE,
        )
    return WorkspacePreferencesResponse(
        configured=True,
        preference_id=pref.preference_id,
        state=pref.state,
        district=pref.district,
        budget_preference_label=pref.budget_preference_label,
        budget_min=float(pref.budget_min) if pref.budget_min is not None else None,
        budget_max=float(pref.budget_max) if pref.budget_max is not None else None,
        budget_currency=pref.budget_currency,
        budget_applies_to=pref.budget_applies_to,
        priorities=list(pref.priorities or []),
        created_at=_ensure_utc(pref.created_at),
        updated_at=_ensure_utc(pref.updated_at),
        privacy_notice=PRIVACY_NOTICE,
    )


def _validate_geography_against_db(
    db: Session,
    *,
    state: str | None,
    district: str | None,
) -> tuple[str | None, str | None]:
    """Validate state/district strictly against real Hospital rows without inventing locations."""
    canonical_state: str | None = None
    canonical_district: str | None = None

    if state is not None:
        matched_state = db.execute(
            select(Hospital.state)
            .where(func.lower(Hospital.state) == state.lower())
            .distinct()
            .limit(1)
        ).scalar_one_or_none()
        if matched_state is None:
            raise AppException(
                status_code=422,
                code="INVALID_STATE",
                message=f"State '{state}' is not present in the available facilities dataset.",
            )
        canonical_state = matched_state

    if district is not None:
        stmt = select(Hospital.district, Hospital.state).where(
            func.lower(Hospital.district) == district.lower()
        )
        if canonical_state is not None:
            stmt = stmt.where(Hospital.state == canonical_state)
        row = db.execute(stmt.distinct().limit(1)).first()
        if row is None:
            raise AppException(
                status_code=422,
                code="INVALID_DISTRICT",
                message=f"District '{district}' is not present in the available facilities dataset.",
            )
        canonical_district = row[0]
        if canonical_state is None:
            canonical_state = row[1]

    return canonical_state, canonical_district


def get_preferences(db: Session, workspace: Workspace) -> WorkspacePreferencesResponse:
    """Retrieve persisted preferences for the verified workspace without inventing defaults."""
    pref = db.execute(
        select(WorkspacePreference).where(
            WorkspacePreference.workspace_id == workspace.workspace_id
        )
    ).scalar_one_or_none()
    return _to_response(pref)


def upsert_preferences(
    db: Session,
    workspace: Workspace,
    payload: WorkspacePreferencesUpdateRequest,
) -> WorkspacePreferencesResponse:
    """Create or update workspace preferences as the single source of truth for budget range."""
    canonical_state, canonical_district = _validate_geography_against_db(
        db,
        state=payload.state,
        district=payload.district,
    )

    budget_min: Decimal | None = payload.budget_min
    budget_max: Decimal | None = payload.budget_max
    budget_currency: str | None = payload.budget_currency

    if payload.budget_preference_label is not None:
        derived_min, derived_max, derived_currency = BUDGET_PREFERENCE_RANGES[
            payload.budget_preference_label
        ]
        # Respect explicit bounds only if label wasn't supplying standard range; otherwise derive cleanly.
        if budget_min is None and budget_max is None:
            budget_min = derived_min
            budget_max = derived_max
            budget_currency = budget_currency or derived_currency
        elif budget_currency is None:
            budget_currency = derived_currency or "INR"
    elif budget_min is not None or budget_max is not None:
        budget_currency = budget_currency or "INR"

    if budget_min is not None and budget_max is not None and budget_max < budget_min:
        raise AppException(
            status_code=422,
            code="INVALID_BUDGET_RANGE",
            message="budget_max must be greater than or equal to budget_min.",
        )

    now = datetime.now(timezone.utc)
    pref = db.execute(
        select(WorkspacePreference).where(
            WorkspacePreference.workspace_id == workspace.workspace_id
        )
    ).scalar_one_or_none()

    if pref is None:
        pref = WorkspacePreference(
            preference_id=f"pref_{uuid.uuid4().hex}",
            workspace_id=workspace.workspace_id,
            state=canonical_state,
            district=canonical_district,
            budget_preference_label=payload.budget_preference_label,
            budget_min=budget_min,
            budget_max=budget_max,
            budget_currency=budget_currency,
            budget_applies_to=payload.budget_applies_to,
            priorities=list(payload.priorities),
            created_at=now,
            updated_at=now,
        )
        db.add(pref)
    else:
        pref.state = canonical_state
        pref.district = canonical_district
        pref.budget_preference_label = payload.budget_preference_label
        pref.budget_min = budget_min
        pref.budget_max = budget_max
        pref.budget_currency = budget_currency
        pref.budget_applies_to = payload.budget_applies_to
        pref.priorities = list(payload.priorities)
        pref.updated_at = now

    workspace.updated_at = now
    db.commit()
    db.refresh(pref)
    return _to_response(pref)

"""Pydantic v2 schemas for workspace-scoped personal care plan checklists."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


CarePlanStatus = Literal["in_progress", "completed"]


class CarePlanCreateRequest(BaseModel):
    """Request body to create a user-entered organizational care plan."""

    model_config = ConfigDict(extra="forbid")

    plan_name: str = Field(min_length=1, max_length=200)

    @field_validator("plan_name")
    @classmethod
    def normalize_plan_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("plan_name must not be blank.")
        return cleaned


class CarePlanUpdateRequest(BaseModel):
    """Request body to rename or toggle completion status of an existing care plan."""

    model_config = ConfigDict(extra="forbid")

    plan_name: str | None = Field(default=None, min_length=1, max_length=200)
    status: CarePlanStatus | None = None

    @field_validator("plan_name")
    @classmethod
    def normalize_optional_plan_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("plan_name must not be blank.")
        return cleaned


class CarePlanOut(BaseModel):
    """Persisted workspace-scoped care plan checklist entry."""

    plan_id: str
    plan_name: str
    status: CarePlanStatus
    created_at: datetime
    updated_at: datetime


class CarePlanListResponse(BaseModel):
    """Workspace-scoped list of care plans with live status counts."""

    items: list[CarePlanOut]
    total_count: int
    completed_count: int
    in_progress_count: int
    disclaimer: str


class CarePlanDeleteResponse(BaseModel):
    """Confirmation payload after deleting a workspace-scoped care plan."""

    deleted: bool
    plan_id: str

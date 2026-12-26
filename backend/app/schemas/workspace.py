"""Pydantic v2 schemas for anonymous workspaces, preferences, budgets, and planned expenses."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


BUDGET_PREFERENCE_RANGES: dict[str, tuple[Decimal | None, Decimal | None, str | None]] = {
    "Under ₹1,000": (Decimal("0.00"), Decimal("1000.00"), "INR"),
    "₹1,000 – ₹3,000": (Decimal("1000.00"), Decimal("3000.00"), "INR"),
    "₹3,000 – ₹5,000": (Decimal("3000.00"), Decimal("5000.00"), "INR"),
    "₹5,000 – ₹10,000": (Decimal("5000.00"), Decimal("10000.00"), "INR"),
    "₹10,000 – ₹25,000": (Decimal("10000.00"), Decimal("25000.00"), "INR"),
    "Above ₹25,000": (Decimal("25000.00"), None, "INR"),
    "Not sure yet": (None, None, None),
}

ALLOWED_BUDGET_APPLIES_TO: tuple[str, ...] = ("One service", "Overall care")
ALLOWED_PRIORITIES: tuple[str, ...] = (
    "cost",
    "clarity",
    "public",
    "nearby",
    "empanelment",
)
ALLOWED_EXPENSE_CATEGORIES: tuple[str, ...] = (
    "Consultation",
    "Diagnostic test",
    "Travel",
    "Procedure",
    "Medicine",
    "Other",
)

_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
MAX_MONETARY_AMOUNT = Decimal("99999999.99")


# ---------------------------------------------------------------------------
# Workspace schemas
# ---------------------------------------------------------------------------

class WorkspaceCreateResponse(BaseModel):
    """Returned once on workspace creation; raw token is never stored or re-shown."""

    workspace_id: str
    workspace_token: str
    workspace_status: Literal["active", "revoked", "expired"]
    created_at: datetime
    expires_at: datetime
    storage_notice: str


class WorkspaceCurrentResponse(BaseModel):
    """Current anonymous workspace metadata (never echoes raw token)."""

    workspace_id: str
    workspace_status: Literal["active", "revoked", "expired"]
    created_at: datetime
    updated_at: datetime
    last_accessed_at: datetime
    expires_at: datetime
    has_preferences: bool
    has_custom_budget: bool
    planned_expenses_count: int


class WorkspaceRevokeResponse(BaseModel):
    """Confirmation after revoking the active anonymous workspace token."""

    workspace_id: str
    workspace_status: Literal["revoked"]
    message: str


# ---------------------------------------------------------------------------
# Preferences schemas
# ---------------------------------------------------------------------------

class WorkspacePreferencesUpdateRequest(BaseModel):
    """Update workspace preferences validated strictly against DB geography and controlled options."""

    model_config = ConfigDict(extra="forbid")

    state: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    budget_preference_label: str | None = Field(default=None, max_length=64)
    budget_min: Decimal | None = Field(default=None, ge=0, le=MAX_MONETARY_AMOUNT)
    budget_max: Decimal | None = Field(default=None, ge=0, le=MAX_MONETARY_AMOUNT)
    budget_currency: str | None = Field(default=None, max_length=8)
    budget_applies_to: Literal["One service", "Overall care"] | None = None
    priorities: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("state", "district", "budget_preference_label", mode="before")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None

    @field_validator("budget_currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip().upper()
        if not cleaned:
            return None
        if not _CURRENCY_RE.match(cleaned):
            raise ValueError("budget_currency must be a 3-letter ISO code (e.g. INR).")
        return cleaned

    @field_validator("budget_preference_label")
    @classmethod
    def validate_budget_label(cls, value: str | None) -> str | None:
        if value is not None and value not in BUDGET_PREFERENCE_RANGES:
            raise ValueError(
                f"budget_preference_label must be one of {list(BUDGET_PREFERENCE_RANGES.keys())}."
            )
        return value

    @field_validator("priorities")
    @classmethod
    def validate_priorities(cls, value: list[str]) -> list[str]:
        deduped: list[str] = []
        allowed_set = set(ALLOWED_PRIORITIES)
        for item in value:
            cleaned = str(item).strip()
            if cleaned not in allowed_set:
                raise ValueError(
                    f"Unsupported priority '{cleaned}'. Allowed: {list(ALLOWED_PRIORITIES)}."
                )
            if cleaned not in deduped:
                deduped.append(cleaned)
        return deduped


class WorkspacePreferencesResponse(BaseModel):
    """Persisted workspace preferences (no invented defaults when unconfigured)."""

    configured: bool
    preference_id: str | None = None
    state: str | None = None
    district: str | None = None
    budget_preference_label: str | None = None
    budget_min: float | None = None
    budget_max: float | None = None
    budget_currency: str | None = None
    budget_applies_to: str | None = None
    priorities: list[str] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None
    privacy_notice: str


# ---------------------------------------------------------------------------
# Budget & Planned Expenses schemas
# ---------------------------------------------------------------------------

class BudgetUpdateRequest(BaseModel):
    """Create, update, or clear (budget_limit=null) an explicit custom workspace budget."""

    model_config = ConfigDict(extra="forbid")

    budget_limit: Decimal | None = Field(default=None, gt=0, le=MAX_MONETARY_AMOUNT)
    currency: str = Field(default="INR", max_length=8)
    budget_context: str | None = Field(default=None, max_length=64)

    @field_validator("currency", mode="before")
    @classmethod
    def validate_iso_currency(cls, value: str) -> str:
        cleaned = str(value).strip().upper()
        if not _CURRENCY_RE.match(cleaned):
            raise ValueError("currency must be a 3-letter ISO code (e.g. INR).")
        return cleaned

    @field_validator("budget_context", mode="before")
    @classmethod
    def strip_context(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None


class PlannedExpenseCreateRequest(BaseModel):
    """Request body to create a user-entered planned healthcare expense."""

    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0, le=MAX_MONETARY_AMOUNT)
    currency: str = Field(default="INR", max_length=8)
    category: Literal[
        "Consultation",
        "Diagnostic test",
        "Travel",
        "Procedure",
        "Medicine",
        "Other",
    ]

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("description must not be blank.")
        return cleaned

    @field_validator("currency", mode="before")
    @classmethod
    def validate_expense_currency(cls, value: str) -> str:
        cleaned = str(value).strip().upper()
        if not _CURRENCY_RE.match(cleaned):
            raise ValueError("currency must be a 3-letter ISO code (e.g. INR).")
        return cleaned


class PlannedExpenseUpdateRequest(BaseModel):
    """Request body to update one or more fields of an existing planned expense."""

    model_config = ConfigDict(extra="forbid")

    description: str | None = Field(default=None, min_length=1, max_length=200)
    amount: Decimal | None = Field(default=None, gt=0, le=MAX_MONETARY_AMOUNT)
    currency: str | None = Field(default=None, max_length=8)
    category: (
        Literal[
            "Consultation",
            "Diagnostic test",
            "Travel",
            "Procedure",
            "Medicine",
            "Other",
        ]
        | None
    ) = None

    @field_validator("description")
    @classmethod
    def validate_optional_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("description must not be blank.")
        return cleaned

    @field_validator("currency", mode="before")
    @classmethod
    def validate_optional_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = str(value).strip().upper()
        if not _CURRENCY_RE.match(cleaned):
            raise ValueError("currency must be a 3-letter ISO code (e.g. INR).")
        return cleaned


class PlannedExpenseOut(BaseModel):
    """Persisted user-entered planned expense."""

    expense_id: str
    description: str
    amount: float
    currency: str
    category: str
    budget_id: str | None = None
    created_at: datetime
    updated_at: datetime


class PlannedExpenseListResponse(BaseModel):
    """Workspace-scoped planned expenses list with Decimal-computed totals."""

    items: list[PlannedExpenseOut]
    total_count: int
    currency_status: Literal["empty", "single_currency", "mixed_currencies"]
    allocated_amount: float | None = None
    allocated_totals_by_currency: dict[str, float]


class BudgetSummaryResponse(BaseModel):
    """Computed budget status derived from saved preferences/custom plan and persisted expenses."""

    budget_id: str | None = None
    budget_limit: float | None = None
    budget_currency: str | None = None
    budget_source: Literal[
        "custom_budget_plan",
        "preference_range_upper",
        "open_ended_preference",
        "not_configured",
    ]
    budget_preference_label: str | None = None
    budget_min: float | None = None
    budget_max: float | None = None
    budget_context: str | None = None
    allocated_amount: float | None = None
    allocated_totals_by_currency: dict[str, float]
    currency_status: Literal["empty", "single_currency", "mixed_currencies"]
    remaining_amount: float | None = None
    is_over_budget: bool | None = None
    over_budget_amount: float | None = None
    utilization_pct: float | None = None
    expenses_count: int
    expenses: list[PlannedExpenseOut]
    updated_at: datetime | None = None
    disclaimer: str


class ExpenseDeleteResponse(BaseModel):
    """Confirmation payload after deleting a workspace-scoped planned expense."""

    deleted: bool
    expense_id: str

"""Workspace-scoped preferences and privacy configuration model."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class WorkspacePreference(Base):
    """Single source of truth for saved district, budget preference band, and priorities."""

    __tablename__ = "workspace_preferences"
    __table_args__ = (
        CheckConstraint(
            "budget_min IS NULL OR budget_min >= 0",
            name="non_negative_budget_min",
        ),
        CheckConstraint(
            "budget_max IS NULL OR budget_max >= 0",
            name="non_negative_budget_max",
        ),
        CheckConstraint(
            "budget_min IS NULL OR budget_max IS NULL OR budget_max >= budget_min",
            name="budget_range_order",
        ),
        CheckConstraint(
            "budget_applies_to IS NULL OR budget_applies_to IN ('One service', 'Overall care')",
            name="valid_budget_applies_to",
        ),
    )

    preference_id: Mapped[str] = mapped_column(Text, primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("workspaces.workspace_id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    district: Mapped[str | None] = mapped_column(String(120), nullable=True)
    budget_preference_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    budget_min: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    budget_max: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    budget_currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    budget_applies_to: Mapped[str | None] = mapped_column(String(32), nullable=True)
    priorities: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    workspace: Mapped["Workspace"] = relationship(back_populates="preferences")

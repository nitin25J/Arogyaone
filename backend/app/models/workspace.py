"""Anonymous workspace ownership model (stores SHA-256 token hash only)."""

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Workspace(Base):
    """Anonymous persistent workspace authenticated via hashed X-Workspace-Token."""

    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint(
            "workspace_status IN ('active', 'revoked', 'expired')",
            name="valid_workspace_status",
        ),
        Index("ix_workspaces_status", "workspace_status"),
        Index("ix_workspaces_expires_at", "expires_at"),
    )

    workspace_id: Mapped[str] = mapped_column(Text, primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    workspace_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="active",
        server_default="active",
    )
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
    last_accessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    preferences: Mapped["WorkspacePreference | None"] = relationship(
        back_populates="workspace",
        uselist=False,
        cascade="all, delete-orphan",
    )
    budget_plan: Mapped["BudgetPlan | None"] = relationship(
        back_populates="workspace",
        uselist=False,
        cascade="all, delete-orphan",
    )
    planned_expenses: Mapped[list["PlannedExpense"]] = relationship(
        back_populates="workspace",
        cascade="all, delete-orphan",
    )
    care_plans: Mapped[list["CarePlan"]] = relationship(
        back_populates="workspace",
        cascade="all, delete-orphan",
    )

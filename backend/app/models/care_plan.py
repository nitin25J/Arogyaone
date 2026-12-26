"""Workspace-scoped personal care plan checklist model (organizational only, non-clinical)."""

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class CarePlan(Base):
    """User-created care plan checklist item scoped to an anonymous workspace."""

    __tablename__ = "care_plans"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress', 'completed')",
            name="valid_status",
        ),
        UniqueConstraint(
            "workspace_id",
            "plan_name",
            name="uq_care_plans_workspace_plan_name",
        ),
        Index("ix_care_plans_workspace_id", "workspace_id"),
        Index("ix_care_plans_workspace_status", "workspace_id", "status"),
    )

    plan_id: Mapped[str] = mapped_column(Text, primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("workspaces.workspace_id", ondelete="CASCADE"),
        nullable=False,
    )
    plan_name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="in_progress",
        server_default="in_progress",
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

    workspace: Mapped["Workspace"] = relationship(back_populates="care_plans")

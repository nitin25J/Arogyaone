"""Optional custom budget plan override model scoped to an anonymous workspace."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class BudgetPlan(Base):
    """Stores an explicit user budget override; otherwise budget derives from workspace_preferences."""

    __tablename__ = "budget_plans"
    __table_args__ = (
        CheckConstraint(
            "budget_limit IS NULL OR budget_limit > 0",
            name="positive_budget_limit",
        ),
    )

    budget_id: Mapped[str] = mapped_column(Text, primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("workspaces.workspace_id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    budget_limit: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
        default="INR",
        server_default="INR",
    )
    budget_context: Mapped[str | None] = mapped_column(String(64), nullable=True)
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

    workspace: Mapped["Workspace"] = relationship(back_populates="budget_plan")
    expenses: Mapped[list["PlannedExpense"]] = relationship(back_populates="budget_plan")

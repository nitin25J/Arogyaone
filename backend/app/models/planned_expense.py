"""User-entered planned expense model (personal estimates, not hospital quotes)."""

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class PlannedExpense(Base):
    """Workspace-scoped planned healthcare expense entered by the user."""

    __tablename__ = "planned_expenses"
    __table_args__ = (
        CheckConstraint("amount > 0", name="positive_amount"),
        CheckConstraint(
            "category IN ('Consultation', 'Diagnostic test', 'Travel', 'Procedure', 'Medicine', 'Other')",
            name="valid_category",
        ),
        Index("ix_planned_expenses_workspace_id", "workspace_id"),
        Index("ix_planned_expenses_budget_id", "budget_id"),
    )

    expense_id: Mapped[str] = mapped_column(Text, primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("workspaces.workspace_id", ondelete="CASCADE"),
        nullable=False,
    )
    budget_id: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("budget_plans.budget_id", ondelete="SET NULL"),
        nullable=True,
    )
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
        default="INR",
        server_default="INR",
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)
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

    workspace: Mapped["Workspace"] = relationship(back_populates="planned_expenses")
    budget_plan: Mapped["BudgetPlan | None"] = relationship(back_populates="expenses")

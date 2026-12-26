"""add_workspace_budget_preferences

Revision ID: d4f8a21b9c0e
Revises: ce1c86df94c5
Create Date: 2026-12-21 17:25:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d4f8a21b9c0e"
down_revision: Union[str, Sequence[str], None] = "ce1c86df94c5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

WORKSPACE_TABLES = (
    "workspaces",
    "workspace_preferences",
    "budget_plans",
    "planned_expenses",
)


def upgrade() -> None:
    """Create anonymous workspace, preferences, budget plan, and planned expenses tables."""
    op.create_table(
        "workspaces",
        sa.Column("workspace_id", sa.Text(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("workspace_status", sa.String(length=32), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_accessed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "workspace_status IN ('active', 'revoked', 'expired')",
            name=op.f("ck_workspaces_valid_workspace_status"),
        ),
        sa.PrimaryKeyConstraint("workspace_id", name=op.f("pk_workspaces")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_workspaces_token_hash")),
    )
    op.create_index("ix_workspaces_status", "workspaces", ["workspace_status"], unique=False)
    op.create_index("ix_workspaces_expires_at", "workspaces", ["expires_at"], unique=False)

    op.create_table(
        "workspace_preferences",
        sa.Column("preference_id", sa.Text(), nullable=False),
        sa.Column("workspace_id", sa.Text(), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=True),
        sa.Column("district", sa.String(length=120), nullable=True),
        sa.Column("budget_preference_label", sa.String(length=64), nullable=True),
        sa.Column("budget_min", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("budget_max", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("budget_currency", sa.String(length=8), nullable=True),
        sa.Column("budget_applies_to", sa.String(length=32), nullable=True),
        sa.Column("priorities", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "budget_min IS NULL OR budget_min >= 0",
            name=op.f("ck_workspace_preferences_non_negative_budget_min"),
        ),
        sa.CheckConstraint(
            "budget_max IS NULL OR budget_max >= 0",
            name=op.f("ck_workspace_preferences_non_negative_budget_max"),
        ),
        sa.CheckConstraint(
            "budget_min IS NULL OR budget_max IS NULL OR budget_max >= budget_min",
            name=op.f("ck_workspace_preferences_budget_range_order"),
        ),
        sa.CheckConstraint(
            "budget_applies_to IS NULL OR budget_applies_to IN ('One service', 'Overall care')",
            name=op.f("ck_workspace_preferences_valid_budget_applies_to"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.workspace_id"],
            name=op.f("fk_workspace_preferences_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("preference_id", name=op.f("pk_workspace_preferences")),
        sa.UniqueConstraint("workspace_id", name=op.f("uq_workspace_preferences_workspace_id")),
    )

    op.create_table(
        "budget_plans",
        sa.Column("budget_id", sa.Text(), nullable=False),
        sa.Column("workspace_id", sa.Text(), nullable=False),
        sa.Column("budget_limit", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("currency", sa.String(length=8), server_default="INR", nullable=False),
        sa.Column("budget_context", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "budget_limit IS NULL OR budget_limit > 0",
            name=op.f("ck_budget_plans_positive_budget_limit"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.workspace_id"],
            name=op.f("fk_budget_plans_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("budget_id", name=op.f("pk_budget_plans")),
        sa.UniqueConstraint("workspace_id", name=op.f("uq_budget_plans_workspace_id")),
    )

    op.create_table(
        "planned_expenses",
        sa.Column("expense_id", sa.Text(), nullable=False),
        sa.Column("workspace_id", sa.Text(), nullable=False),
        sa.Column("budget_id", sa.Text(), nullable=True),
        sa.Column("description", sa.String(length=200), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=8), server_default="INR", nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "amount > 0",
            name=op.f("ck_planned_expenses_positive_amount"),
        ),
        sa.CheckConstraint(
            "category IN ('Consultation', 'Diagnostic test', 'Travel', 'Procedure', 'Medicine', 'Other')",
            name=op.f("ck_planned_expenses_valid_category"),
        ),
        sa.ForeignKeyConstraint(
            ["budget_id"],
            ["budget_plans.budget_id"],
            name=op.f("fk_planned_expenses_budget_id_budget_plans"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.workspace_id"],
            name=op.f("fk_planned_expenses_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("expense_id", name=op.f("pk_planned_expenses")),
    )
    op.create_index("ix_planned_expenses_workspace_id", "planned_expenses", ["workspace_id"], unique=False)
    op.create_index("ix_planned_expenses_budget_id", "planned_expenses", ["budget_id"], unique=False)

    # Match existing Supabase security posture (RLS enabled, no public anon policies).
    if op.get_bind().dialect.name == "postgresql":
        for table_name in WORKSPACE_TABLES:
            op.execute(sa.text(f'ALTER TABLE public."{table_name}" ENABLE ROW LEVEL SECURITY'))


def downgrade() -> None:
    """Drop workspace, preferences, budget plan, and planned expenses tables in reverse order."""
    op.drop_index("ix_planned_expenses_budget_id", table_name="planned_expenses")
    op.drop_index("ix_planned_expenses_workspace_id", table_name="planned_expenses")
    op.drop_table("planned_expenses")
    op.drop_table("budget_plans")
    op.drop_table("workspace_preferences")
    op.drop_index("ix_workspaces_expires_at", table_name="workspaces")
    op.drop_index("ix_workspaces_status", table_name="workspaces")
    op.drop_table("workspaces")

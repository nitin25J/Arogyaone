"""add_care_plans

Revision ID: e7b3c91a4d2f
Revises: d4f8a21b9c0e
Create Date: 2026-12-21 17:48:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e7b3c91a4d2f"
down_revision: Union[str, Sequence[str], None] = "d4f8a21b9c0e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create workspace-scoped care_plans checklist table (non-clinical)."""
    op.create_table(
        "care_plans",
        sa.Column("plan_id", sa.Text(), nullable=False),
        sa.Column("workspace_id", sa.Text(), nullable=False),
        sa.Column("plan_name", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="in_progress", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('in_progress', 'completed')",
            name=op.f("ck_care_plans_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.workspace_id"],
            name=op.f("fk_care_plans_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("plan_id", name=op.f("pk_care_plans")),
        sa.UniqueConstraint(
            "workspace_id",
            "plan_name",
            name=op.f("uq_care_plans_workspace_plan_name"),
        ),
    )
    op.create_index("ix_care_plans_workspace_id", "care_plans", ["workspace_id"], unique=False)
    op.create_index(
        "ix_care_plans_workspace_status",
        "care_plans",
        ["workspace_id", "status"],
        unique=False,
    )

    if op.get_bind().dialect.name == "postgresql":
        op.execute(sa.text('ALTER TABLE public."care_plans" ENABLE ROW LEVEL SECURITY'))


def downgrade() -> None:
    """Drop care_plans table and its indexes."""
    op.drop_index("ix_care_plans_workspace_status", table_name="care_plans")
    op.drop_index("ix_care_plans_workspace_id", table_name="care_plans")
    op.drop_table("care_plans")

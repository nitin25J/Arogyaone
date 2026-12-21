"""add_source_pricing_scope

Revision ID: abe17b40e99d
Revises: 1160783d8305
Create Date: 2026-12-21 02:04:47.920302

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'abe17b40e99d'
down_revision: Union[str, Sequence[str], None] = '1160783d8305'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


VERIFIED_SOURCE_PRICING_SCOPES: tuple[tuple[str, str], ...] = (
    (
        'SRC_DIAG_LIST',
        'Reference Standard Rate — Not hospital-specific',
    ),
    (
        'SRC_CGHS_BPL',
        'CGHS Bhopal Reference Rate — Not hospital-specific',
    ),
    (
        'SRC_PMBI_MRP',
        'PMBI Reference MRP (per source unit_size) — Not guaranteed pharmacy selling price',
    ),
)


def upgrade() -> None:
    """Apply schema upgrade."""
    op.add_column('sources', sa.Column('pricing_scope', sa.Text(), nullable=True))

    sources_table = sa.table(
        'sources',
        sa.column('source_id', sa.Text()),
        sa.column('pricing_scope', sa.Text()),
    )
    conn = op.get_bind()
    for src_id, scope in VERIFIED_SOURCE_PRICING_SCOPES:
        conn.execute(
            sa.update(sources_table)
            .where(sources_table.c.source_id == src_id)
            .values(pricing_scope=scope)
        )


def downgrade() -> None:
    """Revert schema upgrade."""
    op.drop_column('sources', 'pricing_scope')

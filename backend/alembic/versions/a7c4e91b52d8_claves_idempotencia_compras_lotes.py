"""claves de idempotencia en compras y lotes de fabricación

Revision ID: a7c4e91b52d8
Revises: 48d190e7843b
Create Date: 2026-11-14 00:00:00.000000

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = 'a7c4e91b52d8'
down_revision: str | None = '48d190e7843b'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        'ingredient_purchases',
        sa.Column('idempotency_key', sa.String(length=100), nullable=True),
    )
    op.create_index(
        op.f('ix_ingredient_purchases_idempotency_key'),
        'ingredient_purchases',
        ['idempotency_key'],
        unique=True,
    )
    op.add_column(
        'production_batches',
        sa.Column('idempotency_key', sa.String(length=100), nullable=True),
    )
    op.create_index(
        op.f('ix_production_batches_idempotency_key'),
        'production_batches',
        ['idempotency_key'],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_production_batches_idempotency_key'), table_name='production_batches')
    op.drop_column('production_batches', 'idempotency_key')
    op.drop_index(op.f('ix_ingredient_purchases_idempotency_key'), table_name='ingredient_purchases')
    op.drop_column('ingredient_purchases', 'idempotency_key')

"""Gastos: idempotencia y anulación; alimentación: snapshots de costo

Revision ID: b7e4f2a91c3d
Revises: c3f8a1d5e2b4
Create Date: 2026-11-16 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7e4f2a91c3d"
down_revision: str | None = "c3f8a1d5e2b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- expenses: idempotencia y anulación auditable (sin borrado físico) ---
    op.add_column(
        "expenses", sa.Column("idempotency_key", sa.String(length=100), nullable=True)
    )
    op.create_index(
        op.f("ix_expenses_idempotency_key"),
        "expenses",
        ["idempotency_key"],
        unique=True,
    )
    op.add_column(
        "expenses", sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("expenses", sa.Column("voided_by", sa.UUID(), nullable=True))
    op.add_column("expenses", sa.Column("void_reason", sa.Text(), nullable=True))
    op.create_foreign_key(
        "fk_expenses_voided_by_users", "expenses", "users", ["voided_by"], ["id"]
    )
    op.create_index(op.f("ix_expenses_voided_by"), "expenses", ["voided_by"])

    # --- feeding_records: costo unitario del concentrado congelado al registrar ---
    op.add_column(
        "feeding_records",
        sa.Column("unit_cost_per_kg_snapshot", sa.Numeric(14, 4), nullable=True),
    )

    # --- feeding_record_animals: costo por animal congelado al registrar ---
    op.add_column(
        "feeding_record_animals",
        sa.Column("cost_snapshot", sa.Numeric(14, 4), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("feeding_record_animals", "cost_snapshot")
    op.drop_column("feeding_records", "unit_cost_per_kg_snapshot")

    op.drop_index(op.f("ix_expenses_voided_by"), table_name="expenses")
    op.drop_constraint("fk_expenses_voided_by_users", "expenses", type_="foreignkey")
    op.drop_column("expenses", "void_reason")
    op.drop_column("expenses", "voided_by")
    op.drop_column("expenses", "voided_at")
    op.drop_index(op.f("ix_expenses_idempotency_key"), table_name="expenses")
    op.drop_column("expenses", "idempotency_key")

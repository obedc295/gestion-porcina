"""Etapas por finalidad y ciclo de vida de registros de alimentación

Revision ID: c3f8a1d5e2b4
Revises: a7c4e91b52d8
Create Date: 2026-11-15 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3f8a1d5e2b4"
down_revision: str | None = "a7c4e91b52d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- feeding_stages: rangos semiabiertos y ruta por finalidad ---
    op.drop_constraint("ck_feeding_stages_age_range", "feeding_stages", type_="check")
    op.create_check_constraint(
        "ck_feeding_stages_age_range",
        "feeding_stages",
        "end_age_day > start_age_day",
    )
    op.add_column(
        "feeding_stages",
        sa.Column("production_purpose", sa.String(length=32), nullable=True),
    )
    op.create_check_constraint(
        "ck_feeding_stages_production_purpose",
        "feeding_stages",
        "production_purpose IS NULL OR production_purpose IN "
        "('fattening', 'breeding_female', 'breeding_male', 'other')",
    )

    # --- feeding_records: estado, anulación, corrección e idempotencia ---
    op.add_column(
        "feeding_records",
        sa.Column("status", sa.String(length=20), nullable=False, server_default="posted"),
    )
    op.create_check_constraint(
        "ck_feeding_records_status",
        "feeding_records",
        "status IN ('posted', 'voided')",
    )
    op.create_index(op.f("ix_feeding_records_status"), "feeding_records", ["status"])

    op.add_column(
        "feeding_records", sa.Column("voided_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("feeding_records", sa.Column("voided_by", sa.UUID(), nullable=True))
    op.add_column("feeding_records", sa.Column("void_reason", sa.Text(), nullable=True))
    op.add_column("feeding_records", sa.Column("corrects_record_id", sa.UUID(), nullable=True))
    op.add_column(
        "feeding_records", sa.Column("idempotency_key", sa.String(length=100), nullable=True)
    )

    op.create_foreign_key(
        "fk_feeding_records_voided_by_users",
        "feeding_records",
        "users",
        ["voided_by"],
        ["id"],
    )
    op.create_foreign_key(
        "fk_feeding_records_corrects_record_id_feeding_records",
        "feeding_records",
        "feeding_records",
        ["corrects_record_id"],
        ["id"],
    )
    op.create_index(op.f("ix_feeding_records_voided_by"), "feeding_records", ["voided_by"])
    op.create_index(
        op.f("ix_feeding_records_corrects_record_id"),
        "feeding_records",
        ["corrects_record_id"],
    )
    op.create_index(
        op.f("ix_feeding_records_idempotency_key"),
        "feeding_records",
        ["idempotency_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_feeding_records_idempotency_key"), table_name="feeding_records")
    op.drop_index(op.f("ix_feeding_records_corrects_record_id"), table_name="feeding_records")
    op.drop_index(op.f("ix_feeding_records_voided_by"), table_name="feeding_records")
    op.drop_constraint(
        "fk_feeding_records_corrects_record_id_feeding_records",
        "feeding_records",
        type_="foreignkey",
    )
    op.drop_constraint("fk_feeding_records_voided_by_users", "feeding_records", type_="foreignkey")
    op.drop_column("feeding_records", "idempotency_key")
    op.drop_column("feeding_records", "corrects_record_id")
    op.drop_column("feeding_records", "void_reason")
    op.drop_column("feeding_records", "voided_by")
    op.drop_column("feeding_records", "voided_at")
    op.drop_index(op.f("ix_feeding_records_status"), table_name="feeding_records")
    op.drop_constraint("ck_feeding_records_status", "feeding_records", type_="check")
    op.drop_column("feeding_records", "status")

    op.drop_constraint("ck_feeding_stages_production_purpose", "feeding_stages", type_="check")
    op.drop_column("feeding_stages", "production_purpose")
    op.drop_constraint("ck_feeding_stages_age_range", "feeding_stages", type_="check")
    op.create_check_constraint(
        "ck_feeding_stages_age_range",
        "feeding_stages",
        "end_age_day >= start_age_day",
    )

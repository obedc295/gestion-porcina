from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.animal import Animal
    from app.models.feeding import FeedingStage
    from app.models.production import FeedProduct, ProductionBatch


class FeedingRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "feeding_records"
    __table_args__ = (
        CheckConstraint("record_mode IN ('group', 'individual')", name="ck_feeding_records_mode"),
        CheckConstraint("status IN ('posted', 'voided')", name="ck_feeding_records_status"),
        CheckConstraint("quantity_delivered_kg >= 0", name="ck_feeding_records_delivered"),
        CheckConstraint("leftover_kg >= 0", name="ck_feeding_records_leftover"),
        CheckConstraint("quantity_consumed_kg >= 0", name="ck_feeding_records_consumed"),
        CheckConstraint(
            "leftover_kg <= quantity_delivered_kg", name="ck_feeding_records_leftover_limit"
        ),
        CheckConstraint(
            "quantity_consumed_kg = quantity_delivered_kg - leftover_kg",
            name="ck_feeding_records_consumed_formula",
        ),
        Index("ix_feeding_records_product_date", "feed_product_id", "feeding_date"),
    )

    feeding_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    feed_product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("feed_products.id"), index=True, nullable=False
    )
    production_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("production_batches.id"), index=True
    )
    record_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity_delivered_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    leftover_kg: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal("0"), server_default="0"
    )
    quantity_consumed_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    # Costo PPM del concentrado al momento de contabilizar el consumo (histórico inmutable).
    unit_cost_per_kg_snapshot: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="posted", server_default=text("'posted'"), index=True
    )
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    void_reason: Mapped[str | None] = mapped_column(Text)
    # Registro nuevo que reemplaza a este tras una corrección (nunca se borra).
    corrects_record_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("feeding_records.id"), index=True
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )

    feed_product: Mapped[FeedProduct] = relationship("FeedProduct")
    production_batch: Mapped[ProductionBatch | None] = relationship("ProductionBatch")
    animal_allocations: Mapped[list[FeedingRecordAnimal]] = relationship(
        back_populates="feeding_record", cascade="all, delete-orphan"
    )


class FeedingRecordAnimal(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "feeding_record_animals"
    __table_args__ = (
        UniqueConstraint("feeding_record_id", "animal_id", name="uq_feeding_record_animals_animal"),
        CheckConstraint(
            "allocation_method IN ('equal', 'manual')",
            name="ck_feeding_record_animals_method",
        ),
        CheckConstraint("delivered_share_kg >= 0", name="ck_feeding_record_animals_delivered"),
        CheckConstraint("leftover_share_kg >= 0", name="ck_feeding_record_animals_leftover"),
        CheckConstraint("consumed_share_kg >= 0", name="ck_feeding_record_animals_consumed"),
    )

    feeding_record_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("feeding_records.id"), index=True, nullable=False
    )
    animal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("animals.id"), index=True, nullable=False
    )
    delivered_share_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    leftover_share_kg: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal("0"), server_default="0"
    )
    consumed_share_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    # Costo congelado = consumed_share_kg × unit_cost_per_kg_snapshot del registro.
    cost_snapshot: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    allocation_method: Mapped[str] = mapped_column(String(20), nullable=False)
    stage_id_snapshot: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("feeding_stages.id"), index=True
    )
    recipe_version_id_snapshot: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("recipe_versions.id"), index=True
    )

    feeding_record: Mapped[FeedingRecord] = relationship(back_populates="animal_allocations")
    animal: Mapped[Animal] = relationship("Animal")
    stage: Mapped[FeedingStage | None] = relationship("FeedingStage")

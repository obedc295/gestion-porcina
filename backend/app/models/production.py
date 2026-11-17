from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.feeding import FeedingStage
    from app.models.ingredient import Ingredient
    from app.models.recipe import RecipeVersion


class FeedProduct(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "feed_products"

    name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    stage_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("feeding_stages.id"), index=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    stage: Mapped[FeedingStage | None] = relationship("FeedingStage")


class ProductionBatch(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "production_batches"
    __table_args__ = (
        CheckConstraint("status IN ('posted', 'voided')", name="ck_production_batches_status"),
        CheckConstraint("target_quantity_kg > 0", name="ck_production_batches_target"),
        CheckConstraint("actual_quantity_kg > 0", name="ck_production_batches_actual"),
        CheckConstraint("bag_size_kg > 0", name="ck_production_batches_bag_size"),
        CheckConstraint("bag_count >= 0", name="ck_production_batches_bag_count"),
        CheckConstraint("ingredient_cost_total >= 0", name="ck_production_batches_ingredient_cost"),
        CheckConstraint("manufacturing_overhead_total >= 0", name="ck_production_batches_overhead"),
        CheckConstraint("total_cost >= 0", name="ck_production_batches_total_cost"),
        CheckConstraint("cost_per_kg >= 0", name="ck_production_batches_cost_per_kg"),
        CheckConstraint("cost_per_100lb_bag >= 0", name="ck_production_batches_cost_per_bag"),
        Index("ix_production_batches_product_date", "feed_product_id", "produced_at"),
    )

    batch_code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    produced_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    feed_product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("feed_products.id"), index=True, nullable=False
    )
    recipe_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recipe_versions.id"), index=True, nullable=False
    )
    target_quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    actual_quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    bag_size_kg: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    bag_count: Mapped[int] = mapped_column(Integer, nullable=False)
    ingredient_cost_total: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    manufacturing_overhead_total: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    cost_per_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    cost_per_100lb_bag: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="posted", server_default="posted", index=True
    )
    notes: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )

    feed_product: Mapped[FeedProduct] = relationship()
    recipe_version: Mapped[RecipeVersion] = relationship("RecipeVersion")
    lines: Mapped[list[ProductionBatchLine]] = relationship(
        back_populates="batch", cascade="all, delete-orphan"
    )


class ProductionBatchLine(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "production_batch_lines"
    __table_args__ = (
        CheckConstraint("quantity_kg > 0", name="ck_production_batch_lines_quantity"),
        CheckConstraint(
            "unit_cost_per_kg_snapshot >= 0", name="ck_production_batch_lines_unit_cost"
        ),
        CheckConstraint("line_cost >= 0", name="ck_production_batch_lines_line_cost"),
    )

    production_batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("production_batches.id"), index=True, nullable=False
    )
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ingredients.id"), index=True, nullable=False
    )
    ingredient_name_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    unit_cost_per_kg_snapshot: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    line_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    inventory_movement_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("inventory_movements.id"), index=True
    )

    batch: Mapped[ProductionBatch] = relationship(back_populates="lines")
    ingredient: Mapped[Ingredient] = relationship("Ingredient")

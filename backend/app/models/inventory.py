from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.ingredient import Ingredient
    from app.models.production import FeedProduct


class InventoryMovement(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "inventory_movements"
    __table_args__ = (
        CheckConstraint(
            "item_type IN ('ingredient', 'feed_product')", name="ck_inventory_movements_item_type"
        ),
        CheckConstraint(
            "movement_type IN ('purchase_in', 'production_out', 'production_in', "
            "'feeding_out', 'adjustment_in', 'adjustment_out', 'reversal')",
            name="ck_inventory_movements_type",
        ),
        CheckConstraint("quantity_kg <> 0", name="ck_inventory_movements_quantity"),
        CheckConstraint("unit_cost_per_kg >= 0", name="ck_inventory_movements_unit_cost"),
        CheckConstraint(
            "(item_type = 'ingredient' AND ingredient_id IS NOT NULL AND feed_product_id IS NULL) "
            "OR (item_type = 'feed_product' AND feed_product_id IS NOT NULL "
            "AND ingredient_id IS NULL)",
            name="ck_inventory_movements_item_reference",
        ),
        Index("ix_inventory_movements_ingredient_date", "ingredient_id", "movement_date"),
        Index("ix_inventory_movements_feed_product_date", "feed_product_id", "movement_date"),
    )

    movement_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    item_type: Mapped[str] = mapped_column(String(20), nullable=False)
    ingredient_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ingredients.id"), index=True
    )
    feed_product_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("feed_products.id"), index=True
    )
    movement_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    unit_cost_per_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(50))
    reference_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )

    ingredient: Mapped[Ingredient | None] = relationship("Ingredient")
    feed_product: Mapped[FeedProduct | None] = relationship("FeedProduct")

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Numeric,
    String,
    Text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Ingredient(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ingredients"
    __table_args__ = (CheckConstraint("base_unit = 'kg'", name="ck_ingredients_base_unit"),)

    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    category: Mapped[str | None] = mapped_column(String(100))
    base_unit: Mapped[str] = mapped_column(
        String(10), nullable=False, default="kg", server_default="kg"
    )
    reorder_level_kg: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    notes: Mapped[str | None] = mapped_column(Text)


class Supplier(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "suppliers"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(150))
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )


class IngredientPurchase(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ingredient_purchases"
    __table_args__ = (
        CheckConstraint("status IN ('posted', 'voided')", name="ck_purchases_status"),
        CheckConstraint("subtotal >= 0", name="ck_purchases_subtotal"),
        CheckConstraint("additional_cost >= 0", name="ck_purchases_additional_cost"),
        CheckConstraint("total_cost >= 0", name="ck_purchases_total_cost"),
    )

    purchase_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    supplier_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("suppliers.id"), index=True)
    reference: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="posted", server_default="posted", index=True
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    additional_cost: Mapped[Decimal] = mapped_column(
        Numeric(14, 4), nullable=False, default=Decimal("0"), server_default="0"
    )
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )

    supplier: Mapped[Supplier | None] = relationship()
    lines: Mapped[list[IngredientPurchaseLine]] = relationship(
        back_populates="purchase", cascade="all, delete-orphan"
    )


class IngredientPurchaseLine(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ingredient_purchase_lines"
    __table_args__ = (
        CheckConstraint("unit_original IN ('kg', 'lb')", name="ck_purchase_lines_unit_original"),
        CheckConstraint("quantity_original > 0", name="ck_purchase_lines_quantity_original"),
        CheckConstraint("quantity_kg > 0", name="ck_purchase_lines_quantity_kg"),
        CheckConstraint("unit_price_original >= 0", name="ck_purchase_lines_unit_price_original"),
        CheckConstraint("line_total >= 0", name="ck_purchase_lines_line_total"),
        CheckConstraint("landed_cost_per_kg >= 0", name="ck_purchase_lines_landed_cost_per_kg"),
    )

    purchase_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ingredient_purchases.id"), index=True, nullable=False
    )
    ingredient_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ingredients.id"), index=True, nullable=False
    )
    quantity_original: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    unit_original: Mapped[str] = mapped_column(String(10), nullable=False)
    quantity_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    unit_price_original: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    landed_cost_per_kg: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)

    purchase: Mapped[IngredientPurchase] = relationship(back_populates="lines")
    ingredient: Mapped[Ingredient] = relationship()

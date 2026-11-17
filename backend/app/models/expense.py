from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.animal import Animal


class ExpenseCategory(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "expense_categories"
    __table_args__ = (
        CheckConstraint(
            "cost_behavior IN ('direct_animal', 'shared_farm', 'inventory_related', "
            "'production_overhead')",
            name="ck_expense_categories_cost_behavior",
        ),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    cost_behavior: Mapped[str] = mapped_column(String(30), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )


class Expense(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_expenses_amount"),
        CheckConstraint("status IN ('posted', 'voided')", name="ck_expenses_status"),
        CheckConstraint(
            "allocation_method IS NULL "
            "OR allocation_method IN ('direct', 'equal_animals', 'by_feed_consumption', 'manual')",
            name="ck_expenses_allocation_method",
        ),
        Index("ix_expenses_category_date", "category_id", "expense_date"),
    )

    expense_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("expense_categories.id"), index=True, nullable=False
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    animal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("animals.id"), index=True)
    allocation_method: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="posted", server_default="posted", index=True
    )
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    void_reason: Mapped[str | None] = mapped_column(Text)
    reference: Mapped[str | None] = mapped_column(String(100))
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id"), index=True, nullable=False
    )

    category: Mapped[ExpenseCategory] = relationship()
    animal: Mapped[Animal | None] = relationship("Animal")
    allocations: Mapped[list[ExpenseAllocation]] = relationship(
        back_populates="expense", cascade="all, delete-orphan"
    )


class ExpenseAllocation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "expense_allocations"
    __table_args__ = (
        UniqueConstraint("expense_id", "animal_id", name="uq_expense_allocations_animal"),
        CheckConstraint("allocated_amount >= 0", name="ck_expense_allocations_amount"),
    )

    expense_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("expenses.id"), index=True, nullable=False
    )
    animal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("animals.id"), index=True, nullable=False
    )
    allocated_amount: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    allocation_basis_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    expense: Mapped[Expense] = relationship(back_populates="allocations")
    animal: Mapped[Animal] = relationship("Animal")

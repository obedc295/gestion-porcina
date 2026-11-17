from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SupplierBase(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=150)
    notes: str | None = None
    is_active: bool = True


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=150)
    notes: str | None = None
    is_active: bool | None = None


class SupplierResponse(SupplierBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class IngredientBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    category: str | None = Field(default=None, max_length=100)
    reorder_level_kg: Decimal | None = Field(default=None, ge=0)
    is_active: bool = True
    notes: str | None = None


class IngredientCreate(IngredientBase):
    pass


class IngredientUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    category: str | None = Field(default=None, max_length=100)
    reorder_level_kg: Decimal | None = Field(default=None, ge=0)
    is_active: bool | None = None
    notes: str | None = None


class IngredientResponse(IngredientBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    base_unit: str
    current_stock_kg: Decimal = Decimal("0")
    unit_cost_hnl: Decimal = Decimal("0")
    created_at: datetime
    updated_at: datetime


class PurchaseLineCreate(BaseModel):
    ingredient_id: uuid.UUID
    quantity_original: Decimal = Field(gt=0)
    unit_original: Literal["kg", "lb"]
    unit_price_original: Decimal = Field(ge=0)


class PurchaseCreate(BaseModel):
    purchase_date: date
    supplier_id: uuid.UUID | None = None
    reference: str | None = Field(default=None, max_length=100)
    additional_cost: Decimal = Field(default=Decimal("0"), ge=0)
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)
    lines: list[PurchaseLineCreate] = Field(min_length=1)


class PurchaseLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    ingredient_id: uuid.UUID
    ingredient_name: str | None = None
    quantity_original: Decimal
    unit_original: str
    quantity_kg: Decimal
    unit_price_original: Decimal
    line_total: Decimal
    landed_cost_per_kg: Decimal


class PurchaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    purchase_date: date
    supplier_id: uuid.UUID | None
    supplier_name: str | None = None
    reference: str | None
    status: str
    subtotal: Decimal
    additional_cost: Decimal
    total_cost: Decimal
    notes: str | None
    idempotency_key: str | None = None
    created_by: uuid.UUID
    lines: list[PurchaseLineResponse]
    created_at: datetime


class PriceHistoryEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    purchase_id: uuid.UUID
    purchase_date: date
    supplier_name: str | None = None
    reference: str | None = None
    quantity_original: Decimal
    unit_original: str
    quantity_kg: Decimal
    unit_price_original: Decimal
    line_total: Decimal
    landed_cost_per_kg: Decimal
    status: str

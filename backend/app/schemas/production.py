from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class FeedProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    stage_id: uuid.UUID | None = None
    is_active: bool = True


class FeedProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    stage_id: uuid.UUID | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductionBatchCreate(BaseModel):
    produced_at: datetime
    feed_product_id: uuid.UUID
    recipe_version_id: uuid.UUID
    actual_quantity_kg: Decimal = Field(gt=0)
    target_quantity_kg: Decimal | None = Field(default=None, gt=0)
    manufacturing_overhead_total: Decimal = Field(default=Decimal("0"), ge=0)
    bag_count: int | None = Field(default=None, ge=0)
    notes: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=100)


class ProductionBatchLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    ingredient_id: uuid.UUID
    ingredient_name_snapshot: str
    quantity_kg: Decimal
    unit_cost_per_kg_snapshot: Decimal
    line_cost: Decimal
    share_percent: Decimal = Decimal("0")


class ProductionBatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    batch_code: str
    produced_at: datetime
    feed_product_id: uuid.UUID
    feed_product_name: str | None = None
    recipe_version_id: uuid.UUID
    recipe_id: uuid.UUID | None = None
    recipe_name: str | None = None
    version_number: int | None = None
    target_quantity_kg: Decimal
    actual_quantity_kg: Decimal
    bag_size_kg: Decimal
    bag_count: int
    ingredient_cost_total: Decimal
    manufacturing_overhead_total: Decimal
    total_cost: Decimal
    cost_per_kg: Decimal
    cost_per_100lb_bag: Decimal
    status: str
    notes: str | None
    idempotency_key: str | None = None
    created_by: uuid.UUID
    lines: list[ProductionBatchLineResponse]
    created_at: datetime

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class RecipeLineCreate(BaseModel):
    ingredient_id: uuid.UUID
    quantity_kg: Decimal = Field(gt=0)
    notes: str | None = None


class RecipeBase(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    stage_id: uuid.UUID | None = None
    description: str | None = None
    batch_basis_kg: Decimal = Field(gt=0)
    target_batch_weight_kg: Decimal = Field(gt=0)
    is_active: bool = True


class RecipeCreate(RecipeBase):
    initial_lines: list[RecipeLineCreate] = Field(min_length=1)


class RecipeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    stage_id: uuid.UUID | None = None
    description: str | None = None
    is_active: bool | None = None


class RecipeVersionCreate(BaseModel):
    valid_from: date
    notes: str | None = None
    lines: list[RecipeLineCreate] = Field(min_length=1)
    activate: bool = True


class RecipeLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    ingredient_id: uuid.UUID
    ingredient_name: str | None = None
    quantity_kg: Decimal
    sort_order: int = 0
    notes: str | None = None


class RecipeVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    recipe_id: uuid.UUID
    version_number: int
    valid_from: date
    valid_to: date | None
    status: str
    notes: str | None
    created_by: uuid.UUID
    lines: list[RecipeLineResponse]
    lines_total_kg: Decimal = Decimal("0")
    weight_difference_kg: Decimal = Decimal("0")
    weight_warning: bool = False
    created_at: datetime


class RecipeResponse(RecipeBase):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    active_version: RecipeVersionResponse | None = None
    latest_version_number: int = 0
    lines_total_kg: Decimal = Decimal("0")
    weight_difference_kg: Decimal = Decimal("0")
    weight_warning: bool = False


class RecipeCostLine(BaseModel):
    ingredient_id: uuid.UUID
    ingredient_name: str
    quantity_kg: Decimal
    unit_cost_per_kg: Decimal
    line_cost: Decimal
    share_percent: Decimal


class RecipeCostEstimate(BaseModel):
    recipe_id: uuid.UUID
    recipe_name: str
    version_id: uuid.UUID
    version_number: int
    target_batch_weight_kg: Decimal
    lines_total_kg: Decimal
    lines: list[RecipeCostLine]
    ingredient_cost_total: Decimal
    computed_at: datetime

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.report import ReportDataFlags

CostBehavior = Literal["direct_animal", "shared_farm", "inventory_related", "production_overhead"]
ExpenseStatus = Literal["posted", "voided"]
AllocationMethod = Literal["direct", "equal_animals", "by_feed_consumption", "manual"]


# --- Categorías de gastos ---


class ExpenseCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    cost_behavior: CostBehavior


class ExpenseCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    cost_behavior: CostBehavior | None = None
    is_active: bool | None = None


class ExpenseCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    cost_behavior: CostBehavior
    is_active: bool
    expense_count: int = 0


# --- Gastos ---


class ExpenseCreate(BaseModel):
    expense_date: date
    category_id: uuid.UUID
    description: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(ge=0)
    animal_id: uuid.UUID | None = None
    reference: str | None = Field(default=None, max_length=100)
    idempotency_key: str | None = Field(default=None, max_length=100)


class ExpenseUpdate(BaseModel):
    expense_date: date | None = None
    category_id: uuid.UUID | None = None
    description: str | None = Field(default=None, min_length=1, max_length=255)
    amount: Decimal | None = Field(default=None, ge=0)
    animal_id: uuid.UUID | None = None
    reference: str | None = Field(default=None, max_length=100)


class ExpenseVoidRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class ExpenseAllocationResponse(BaseModel):
    animal_id: uuid.UUID
    animal_code: str | None = None
    allocated_amount: Decimal
    allocation_basis_snapshot: dict | None = None


class ExpenseResponse(BaseModel):
    id: uuid.UUID
    expense_date: date
    category_id: uuid.UUID
    category_name: str
    cost_behavior: CostBehavior
    description: str
    amount: Decimal
    animal_id: uuid.UUID | None = None
    animal_code: str | None = None
    allocation_method: AllocationMethod | None = None
    status: ExpenseStatus
    voided_at: datetime | None = None
    voided_by: uuid.UUID | None = None
    void_reason: str | None = None
    reference: str | None = None
    idempotency_key: str | None = None
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    allocations: list[ExpenseAllocationResponse] = []


class ExpenseListResponse(BaseModel):
    page: int
    page_size: int
    total: int
    items: list[ExpenseResponse]
    from_date: date | None = None
    to_date: date | None = None


# --- Reportes de costos ---


class AnimalCostRow(BaseModel):
    animal_id: uuid.UUID
    animal_code: str
    feeding_cost_hnl: Decimal
    direct_expense_hnl: Decimal
    shared_expense_hnl: Decimal
    total_hnl: Decimal


class StageCostRow(BaseModel):
    stage_id: uuid.UUID | None = None
    stage_name: str | None = None
    feeding_cost_hnl: Decimal


class GroupCostTotals(BaseModel):
    feeding_cost_hnl: Decimal
    expenses_direct_animal_hnl: Decimal
    expenses_shared_farm_hnl: Decimal
    expenses_inventory_related_hnl: Decimal
    expenses_production_overhead_hnl: Decimal
    expenses_total_hnl: Decimal
    animal_assigned_total_hnl: Decimal
    undistributed_total_hnl: Decimal
    total_hnl: Decimal
    shared_pending_distribution: bool


class AnimalCostsReportResponse(BaseModel):
    from_date: date | None = None
    to_date: date | None = None
    by_animal: list[AnimalCostRow]
    by_stage: list[StageCostRow]
    group: GroupCostTotals
    data_flags: ReportDataFlags
    notes: list[str]


class AnimalFeedingCostItem(BaseModel):
    record_id: uuid.UUID
    feeding_date: date
    feed_product_name: str | None = None
    consumed_share_kg: Decimal
    unit_cost_per_kg: Decimal | None = None
    cost_snapshot: Decimal
    stage_id: uuid.UUID | None = None
    stage_name: str | None = None


class AnimalFeedingCostsResponse(BaseModel):
    animal_id: uuid.UUID
    animal_code: str
    from_date: date | None = None
    to_date: date | None = None
    total_consumed_kg: Decimal
    total_cost_hnl: Decimal
    items: list[AnimalFeedingCostItem]
    by_stage: list[StageCostRow]

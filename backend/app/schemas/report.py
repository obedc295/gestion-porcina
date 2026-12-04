"""Contratos de los reportes del módulo de reportes (Fase 8).

Todos los valores provienen de registros vigentes (posted) o de snapshots
históricos; los campos derivados (promedios, porcentajes) se documentan en
`notes` de cada respuesta. Nunca se mezclan raciones planificadas ni consumos
estimados con datos registrados.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

# --- Comunes ---------------------------------------------------------------


class ReportDataFlags(BaseModel):
    """Filas con datos incompletos dentro del resultado filtrado."""

    # Asignaciones de alimentación sin etapa congelada (stage_id_snapshot null).
    rows_without_stage: int = 0
    # Asignaciones de alimentación sin costo congelado (cost_snapshot null).
    rows_without_cost: int = 0


class ReportPeriod(BaseModel):
    from_date: date | None = None
    to_date: date | None = None


# --- 1. Consumo diario -----------------------------------------------------


class DailyConsumptionRow(BaseModel):
    feeding_date: date
    delivered_kg: Decimal
    leftover_kg: Decimal
    consumed_kg: Decimal
    cost_hnl: Decimal
    missing_cost_allocations: int = 0


class DailyConsumptionTotals(BaseModel):
    delivered_kg: Decimal
    leftover_kg: Decimal
    consumed_kg: Decimal
    cost_hnl: Decimal
    missing_cost_allocations: int = 0


class DailyConsumptionReportResponse(ReportPeriod):
    items: list[DailyConsumptionRow]
    totals: DailyConsumptionTotals
    data_flags: ReportDataFlags
    notes: list[str]


# --- 2. Consumo por cerdo --------------------------------------------------


class ConsumptionAnimalRow(BaseModel):
    animal_id: uuid.UUID
    animal_code: str
    delivered_kg: Decimal
    consumed_kg: Decimal
    cost_hnl: Decimal
    feeding_days: int
    missing_cost_allocations: int = 0


class ConsumptionAnimalTotals(BaseModel):
    delivered_kg: Decimal
    consumed_kg: Decimal
    cost_hnl: Decimal
    animal_count: int


class ConsumptionByAnimalReportResponse(ReportPeriod):
    items: list[ConsumptionAnimalRow]
    totals: ConsumptionAnimalTotals
    data_flags: ReportDataFlags
    notes: list[str]


# --- 3. Consumo por etapa --------------------------------------------------


class ConsumptionStageRow(BaseModel):
    stage_id: uuid.UUID | None = None
    stage_name: str | None = None
    animal_count: int
    consumed_kg: Decimal
    cost_hnl: Decimal


class ConsumptionStageTotals(BaseModel):
    consumed_kg: Decimal
    cost_hnl: Decimal
    stage_count: int


class ConsumptionByStageReportResponse(ReportPeriod):
    items: list[ConsumptionStageRow]
    totals: ConsumptionStageTotals
    data_flags: ReportDataFlags
    notes: list[str]


# --- 4. Consumo del grupo --------------------------------------------------


class GroupConsumptionTotals(BaseModel):
    delivered_kg: Decimal
    leftover_kg: Decimal
    consumed_kg: Decimal
    cost_hnl: Decimal
    record_count: int
    animal_count: int
    feeding_day_count: int
    missing_cost_allocations: int = 0


class GroupConsumptionReportResponse(ReportPeriod):
    totals: GroupConsumptionTotals
    data_flags: ReportDataFlags
    notes: list[str]


# --- 5. Costo de fabricación por saco de 100 lb ----------------------------


class ProductionCostPerBagRow(BaseModel):
    batch_id: uuid.UUID
    batch_code: str
    produced_at: datetime
    feed_product_name: str | None = None
    actual_quantity_kg: Decimal
    bag_size_kg: Decimal
    bag_count: int
    ingredient_cost_hnl: Decimal
    overhead_hnl: Decimal
    total_cost_hnl: Decimal
    cost_per_kg: Decimal
    cost_per_100lb_bag: Decimal


class ProductionCostPerBagTotals(BaseModel):
    batch_count: int
    actual_quantity_kg: Decimal
    total_cost_hnl: Decimal
    # Promedio ponderado calculado: Σ costo total / Σ kg × 45.359237.
    weighted_avg_cost_per_100lb_bag_hnl: Decimal | None = None


class ProductionCostPerBagReportResponse(ReportPeriod):
    items: list[ProductionCostPerBagRow]
    totals: ProductionCostPerBagTotals
    notes: list[str]


# --- 6. Costo de ingredientes (fabricación) --------------------------------


class IngredientCostRow(BaseModel):
    ingredient_id: uuid.UUID
    ingredient_name: str
    quantity_kg: Decimal
    cost_hnl: Decimal
    # Promedio calculado: costo / cantidad del período.
    avg_unit_cost_hnl_per_kg: Decimal | None = None


class IngredientCostTotals(BaseModel):
    batch_count: int
    quantity_kg: Decimal
    cost_hnl: Decimal


class IngredientCostsReportResponse(ReportPeriod):
    items: list[IngredientCostRow]
    totals: IngredientCostTotals
    notes: list[str]


# --- 7. Costo de alimentación por cerdo ------------------------------------


class FeedingCostAnimalRow(BaseModel):
    animal_id: uuid.UUID
    animal_code: str
    consumed_kg: Decimal
    cost_hnl: Decimal
    missing_cost_allocations: int = 0


class FeedingCostAnimalTotals(BaseModel):
    consumed_kg: Decimal
    cost_hnl: Decimal
    animal_count: int


class FeedingCostByAnimalReportResponse(ReportPeriod):
    items: list[FeedingCostAnimalRow]
    totals: FeedingCostAnimalTotals
    data_flags: ReportDataFlags
    notes: list[str]


# --- 8. Costo por etapa ----------------------------------------------------


class CostStageRow(BaseModel):
    stage_id: uuid.UUID | None = None
    stage_name: str | None = None
    animal_count: int
    consumed_kg: Decimal
    cost_hnl: Decimal


class CostStageTotals(BaseModel):
    consumed_kg: Decimal
    cost_hnl: Decimal
    stage_count: int


class CostByStageReportResponse(ReportPeriod):
    items: list[CostStageRow]
    totals: CostStageTotals
    data_flags: ReportDataFlags
    notes: list[str]


# --- 10. Gastos por categoría y período ------------------------------------


class ExpenseCategoryTotalRow(BaseModel):
    category_id: uuid.UUID
    category_name: str
    cost_behavior: str
    expense_count: int
    total_hnl: Decimal


class ExpenseMonthTotalRow(BaseModel):
    # Mes en formato YYYY-MM (fecha local de la granja).
    month: str
    expense_count: int
    total_hnl: Decimal


class ExpensesByCategoryTotals(BaseModel):
    expense_count: int
    total_hnl: Decimal


class ExpensesByCategoryReportResponse(ReportPeriod):
    items: list[ExpenseCategoryTotalRow]
    by_month: list[ExpenseMonthTotalRow]
    totals: ExpensesByCategoryTotals
    notes: list[str]


# --- 11. Comparaciones entre cerdos y grupos -------------------------------


class ComparisonAnimalRow(BaseModel):
    animal_id: uuid.UUID
    animal_code: str
    consumed_kg: Decimal
    feeding_cost_hnl: Decimal
    direct_expense_hnl: Decimal
    shared_expense_hnl: Decimal
    total_cost_hnl: Decimal
    # Diferencia calculada contra el promedio del grupo (animales con datos).
    diff_vs_average_hnl: Decimal
    # Porcentaje calculado del costo asignado total del grupo.
    percent_of_group_total: Decimal | None = None


class ComparisonGroup(BaseModel):
    animal_count: int
    animals_assigned_total_hnl: Decimal
    undistributed_hnl: Decimal
    total_hnl: Decimal
    # Promedio calculado: total asignado / número de animales con datos.
    average_per_animal_hnl: Decimal


class ComparisonReportResponse(ReportPeriod):
    rows: list[ComparisonAnimalRow]
    group: ComparisonGroup
    data_flags: ReportDataFlags
    notes: list[str]


# --- 12. Historial de alimentación, compras y gastos -----------------------


class HistoryEntry(BaseModel):
    entry_date: date
    entry_type: Literal["feeding", "purchase", "expense"]
    reference: str | None = None
    detail: str | None = None
    quantity_kg: Decimal | None = None
    amount_hnl: Decimal | None = None
    status: str
    entity_id: uuid.UUID


class HistoryTypeTotals(BaseModel):
    count: int
    amount_hnl: Decimal


class HistoryTotals(BaseModel):
    feeding: HistoryTypeTotals
    purchase: HistoryTypeTotals
    expense: HistoryTypeTotals


class HistoryReportResponse(ReportPeriod):
    page: int
    page_size: int
    total: int
    items: list[HistoryEntry]
    totals: HistoryTotals
    data_flags: ReportDataFlags
    notes: list[str]

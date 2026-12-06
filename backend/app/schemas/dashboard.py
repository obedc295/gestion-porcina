"""Contratos del panel de indicadores (dashboard).

Todos los valores son agregaciones de lectura sobre registros vigentes
(posted), movimientos de inventario y etapas resueltas con la misma lógica
del módulo de alimentación. No se recalculan costos ni se mezclan valores
planificados con consumos reales.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class DashboardStageCount(BaseModel):
    stage_id: uuid.UUID | None = None
    stage_name: str | None = None
    animal_count: int


class DashboardFeedProductStock(BaseModel):
    id: uuid.UUID
    name: str
    stock_kg: Decimal


class DashboardIngredientBelowReorder(BaseModel):
    id: uuid.UUID
    name: str
    current_stock_kg: Decimal
    reorder_level_kg: Decimal


class DashboardSummaryResponse(BaseModel):
    from_date: date | None = None
    to_date: date | None = None
    active_animals: int
    animals_by_stage: list[DashboardStageCount]
    feed_products: list[DashboardFeedProductStock]
    feed_stock_total_kg: Decimal
    ingredients_below_reorder: list[DashboardIngredientBelowReorder]
    feeding_consumed_kg: Decimal
    feeding_cost_hnl: Decimal
    feeding_record_count: int
    expenses_total_hnl: Decimal
    expense_count: int

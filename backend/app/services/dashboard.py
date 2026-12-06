"""Indicadores del panel principal (Fase 8).

Solo lectura: agrega registros vigentes, movimientos de inventario y etapas
resueltas con la lógica ya existente. No introduce cálculos de costos nuevos
ni sustituye snapshots históricos con valores actuales.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.animal import Animal
from app.models.expense import Expense
from app.models.feeding_record import FeedingRecord
from app.models.inventory import InventoryMovement
from app.models.production import FeedProduct
from app.services import feeding as feeding_service
from app.services import ingredients as ingredients_service
from app.services.reports import _validate_period

ZERO = Decimal("0")
Q4 = Decimal("0.0001")


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Q4)


def _today() -> date:
    return datetime.now(ZoneInfo(get_settings().app_timezone)).date()


def _active_animals_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Animal).where(Animal.status == "active")) or 0


def _animals_by_stage(db: Session) -> list[dict]:
    """Distribución de cerdos activos por su etapa actual.

    Reutiliza `feeding.suggestions`, la misma resolución de etapa (asignación
    auditable o cálculo por edad) que usa el registro de alimentación.
    """
    suggestions = feeding_service.suggestions(db, _today())["animals"]
    grouped: dict[tuple[uuid.UUID | None, str | None], int] = {}
    for item in suggestions:
        key = (item["stage_id"], item["stage_name"])
        grouped[key] = grouped.get(key, 0) + 1

    rows = [
        {"stage_id": stage_id, "stage_name": stage_name, "animal_count": count}
        for (stage_id, stage_name), count in grouped.items()
    ]
    rows.sort(key=lambda row: (row["stage_name"] is None, row["stage_name"] or ""))
    return rows


def _feed_product_stock(db: Session) -> list[dict]:
    """Stock actual de cada concentrado a partir de sus movimientos."""
    products = db.scalars(
        select(FeedProduct).where(FeedProduct.is_active.is_(True)).order_by(FeedProduct.name)
    ).all()

    stock_rows = db.execute(
        select(InventoryMovement.feed_product_id, func.sum(InventoryMovement.quantity_kg))
        .where(
            InventoryMovement.item_type == "feed_product",
            InventoryMovement.feed_product_id.is_not(None),
        )
        .group_by(InventoryMovement.feed_product_id)
    ).all()
    stock_by_product = {row[0]: row[1] for row in stock_rows}

    items = []
    for product in products:
        stock = _quantize(stock_by_product.get(product.id, ZERO))
        items.append({"id": product.id, "name": product.name, "stock_kg": stock})
    return items


def _ingredients_below_reorder(db: Session) -> list[dict]:
    items = []
    for ingredient in ingredients_service.list_ingredients(db):
        reorder = ingredient["reorder_level_kg"]
        if reorder is None:
            continue
        current = ingredient["current_stock_kg"]
        if current < reorder:
            items.append(
                {
                    "id": ingredient["id"],
                    "name": ingredient["name"],
                    "current_stock_kg": current,
                    "reorder_level_kg": reorder,
                }
            )
    return items


def _feeding_totals(
    db: Session, from_date: date | None, to_date: date | None
) -> tuple[Decimal, Decimal, int]:
    summary = feeding_service.summary(db, from_date=from_date, to_date=to_date)
    conds = [FeedingRecord.status == "posted"]
    if from_date:
        conds.append(FeedingRecord.feeding_date >= from_date)
    if to_date:
        conds.append(FeedingRecord.feeding_date <= to_date)
    count = db.scalar(select(func.count()).select_from(FeedingRecord).where(*conds)) or 0
    return summary["group_total_kg"], summary["group_total_cost_hnl"], count


def _expense_totals(
    db: Session, from_date: date | None, to_date: date | None
) -> tuple[Decimal, int]:
    conds = [Expense.status == "posted"]
    if from_date:
        conds.append(Expense.expense_date >= from_date)
    if to_date:
        conds.append(Expense.expense_date <= to_date)
    total, count = db.execute(
        select(func.coalesce(func.sum(Expense.amount), ZERO), func.count(Expense.id)).where(*conds)
    ).one()
    return _quantize(total), count


def summary(db: Session, *, from_date: date | None = None, to_date: date | None = None) -> dict:
    _validate_period(from_date, to_date)

    feed_products = _feed_product_stock(db)
    feed_stock_total = _quantize(sum((item["stock_kg"] for item in feed_products), ZERO))
    feeding_consumed_kg, feeding_cost_hnl, feeding_record_count = _feeding_totals(
        db, from_date, to_date
    )
    expenses_total_hnl, expense_count = _expense_totals(db, from_date, to_date)

    return {
        "from_date": from_date,
        "to_date": to_date,
        "active_animals": _active_animals_count(db),
        "animals_by_stage": _animals_by_stage(db),
        "feed_products": feed_products,
        "feed_stock_total_kg": feed_stock_total,
        "ingredients_below_reorder": _ingredients_below_reorder(db),
        "feeding_consumed_kg": feeding_consumed_kg,
        "feeding_cost_hnl": feeding_cost_hnl,
        "feeding_record_count": feeding_record_count,
        "expenses_total_hnl": expenses_total_hnl,
        "expense_count": expense_count,
    }

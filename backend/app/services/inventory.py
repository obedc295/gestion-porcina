from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.inventory import InventoryMovement


def get_current_stock_and_cost(
    db: Session, ingredient_id: uuid.UUID | None = None, feed_product_id: uuid.UUID | None = None
) -> tuple[Decimal, Decimal]:
    """
    Calcula el stock actual y el costo promedio ponderado (PPM).
    """
    stmt = select(InventoryMovement).order_by(
        InventoryMovement.movement_date.asc(), InventoryMovement.created_at.asc()
    )

    if ingredient_id:
        stmt = stmt.where(InventoryMovement.ingredient_id == ingredient_id)
    elif feed_product_id:
        stmt = stmt.where(InventoryMovement.feed_product_id == feed_product_id)
    else:
        return Decimal("0"), Decimal("0")

    movements = db.scalars(stmt).all()

    total_qty = Decimal("0")
    total_value = Decimal("0")
    avg_cost = Decimal("0")

    for m in movements:
        if m.quantity_kg > 0:
            # Entrada: Recalcular costo promedio si hay stock positivo
            # PPM = (Valor_Actual + Valor_Entrada) / (Cant_Actual + Cant_Entrada)
            new_qty = total_qty + m.quantity_kg
            new_value = total_value + m.total_cost
            if new_qty > 0:
                avg_cost = new_value / new_qty
            total_qty = new_qty
            total_value = new_value
        else:
            # Salida: Mantiene el costo promedio actual
            total_qty += m.quantity_kg
            total_value = total_qty * avg_cost

    return total_qty.quantize(Decimal("0.0001")), avg_cost.quantize(Decimal("0.0001"))


def register_movement(
    db: Session,
    *,
    movement_date: date,
    item_type: str,
    quantity_kg: Decimal,
    unit_cost_per_kg: Decimal,
    movement_type: str,
    user_id: uuid.UUID,
    ingredient_id: uuid.UUID | None = None,
    feed_product_id: uuid.UUID | None = None,
    reference_type: str | None = None,
    reference_id: uuid.UUID | None = None,
    notes: str | None = None,
    idempotency_key: str | None = None,
) -> InventoryMovement:
    total_cost = abs(quantity_kg * unit_cost_per_kg)

    movement = InventoryMovement(
        movement_date=movement_date,
        item_type=item_type,
        ingredient_id=ingredient_id,
        feed_product_id=feed_product_id,
        movement_type=movement_type,
        quantity_kg=quantity_kg,
        unit_cost_per_kg=unit_cost_per_kg,
        total_cost=total_cost,
        reference_type=reference_type,
        reference_id=reference_id,
        idempotency_key=idempotency_key,
        notes=notes,
        created_by=user_id,
    )
    db.add(movement)
    return movement

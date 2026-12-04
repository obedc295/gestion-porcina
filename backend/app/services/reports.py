from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models.animal import Animal
from app.models.expense import Expense, ExpenseAllocation, ExpenseCategory
from app.models.feeding import FeedingStage
from app.models.feeding_record import FeedingRecord, FeedingRecordAnimal
from app.models.production import FeedProduct

ZERO = Decimal("0")
Q4 = Decimal("0.0001")

# Notas metodológicas siempre visibles en el reporte (docs/06 §10–§11).
REPORT_NOTES = [
    (
        "El costo de alimentación usa el costo unitario del concentrado congelado "
        "al registrar el consumo; los cambios posteriores de precio no lo alteran."
    ),
    (
        "Los gastos compartidos de granja (shared_farm) se reparten en partes iguales "
        "entre los cerdo activos al fecha del gasto; el residuo de redondeo va al "
        "primer cerdo por código. Método D-008: equal_animals."
    ),
    (
        "Los gastos de comportamiento inventory_related y production_overhead "
        "permanecen en el total del grupo; no se asignan a cerdos para evitar "
        "doble conteo con el costo de alimentación y fabricación."
    ),
]


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Q4)


def _sum_decimal(values: list[Decimal]) -> Decimal:
    return _quantize(sum(values, ZERO))


def animal_costs_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict:
    """Costo acumulado por cerdo, por etapa y total del grupo.

    - Por cerdo: alimentación (posted) + gastos directos (posted) +
      porción de gastos shared_farm repartida (expense_allocations).
    - Por etapa: solo costo de alimentación.
    - Grupo: alimentación + todos los gastos posted. Conciliación:
      Σ por cerdo + no distribuido (inventory/overhead + shared sin cerdo)
      = total del grupo.
    """
    # --- Alimentación (solo registros vigentes) ---
    feed_conds = [FeedingRecord.status == "posted"]
    if from_date:
        feed_conds.append(FeedingRecord.feeding_date >= from_date)
    if to_date:
        feed_conds.append(FeedingRecord.feeding_date <= to_date)
    if animal_id:
        feed_conds.append(FeedingRecordAnimal.animal_id == animal_id)
    if stage_id:
        feed_conds.append(FeedingRecordAnimal.stage_id_snapshot == stage_id)

    feeding_by_animal = dict(
        db.execute(
            select(
                FeedingRecordAnimal.animal_id,
                func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
            )
            .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
            .where(*feed_conds)
            .group_by(FeedingRecordAnimal.animal_id)
        ).all()
    )

    feeding_by_stage_rows = db.execute(
        select(
            FeedingRecordAnimal.stage_id_snapshot,
            FeedingStage.name,
            func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
        )
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .join(FeedingStage, FeedingRecordAnimal.stage_id_snapshot == FeedingStage.id, isouter=True)
        .where(*feed_conds)
        .group_by(FeedingRecordAnimal.stage_id_snapshot, FeedingStage.name)
        .order_by(FeedingStage.name.asc().nulls_last())
    ).all()

    # --- Condiciones base de gastos (vigentes + período) ---
    expense_base_conds = [Expense.status == "posted"]
    if from_date:
        expense_base_conds.append(Expense.expense_date >= from_date)
    if to_date:
        expense_base_conds.append(Expense.expense_date <= to_date)

    # --- Gastos directos por cerdo ---
    direct_conds = list(expense_base_conds) + [Expense.animal_id.is_not(None)]
    if animal_id:
        direct_conds.append(Expense.animal_id == animal_id)

    direct_by_animal = dict(
        db.execute(
            select(Expense.animal_id, func.coalesce(func.sum(Expense.amount), ZERO))
            .where(*direct_conds)
            .group_by(Expense.animal_id)
        ).all()
    )

    # --- Porción shared_farm por cerdo (expense_allocations) ---
    alloc_conds = list(expense_base_conds) + [
        ExpenseCategory.cost_behavior == "shared_farm",
    ]
    if animal_id:
        alloc_conds.append(ExpenseAllocation.animal_id == animal_id)

    shared_by_animal = dict(
        db.execute(
            select(
                ExpenseAllocation.animal_id,
                func.coalesce(func.sum(ExpenseAllocation.allocated_amount), ZERO),
            )
            .join(Expense, ExpenseAllocation.expense_id == Expense.id)
            .join(ExpenseCategory, Expense.category_id == ExpenseCategory.id)
            .where(*alloc_conds)
            .group_by(ExpenseAllocation.animal_id)
        ).all()
    )

    # Shared total (monto de gastos) vs repartido (asignaciones).
    if animal_id:
        shared_expense_total = _quantize(sum(shared_by_animal.values(), ZERO))
    else:
        shared_expense_total = _quantize(
            db.scalar(
                select(func.coalesce(func.sum(Expense.amount), ZERO))
                .join(ExpenseCategory, Expense.category_id == ExpenseCategory.id)
                .where(*expense_base_conds, ExpenseCategory.cost_behavior == "shared_farm")
            )
            or ZERO
        )
    shared_allocated_total = _quantize(sum(shared_by_animal.values(), ZERO))
    shared_unallocated = _quantize(shared_expense_total - shared_allocated_total)
    if shared_unallocated < ZERO:
        shared_unallocated = ZERO

    # --- Gastos por comportamiento de costo ---
    if animal_id:
        # Vista de un cerdo: solo lo que se le asigna (directo + su porción shared).
        behavior_rows = [
            ("direct_animal", _quantize(sum(direct_by_animal.values(), ZERO))),
            ("shared_farm", shared_allocated_total),
            ("inventory_related", ZERO),
            ("production_overhead", ZERO),
        ]
    else:
        behavior_rows = db.execute(
            select(
                ExpenseCategory.cost_behavior,
                func.coalesce(func.sum(Expense.amount), ZERO),
            )
            .join(ExpenseCategory, Expense.category_id == ExpenseCategory.id)
            .where(*expense_base_conds)
            .group_by(ExpenseCategory.cost_behavior)
        ).all()
    expenses_by_behavior = {behavior: _quantize(amount) for behavior, amount in behavior_rows}
    for behavior in ("direct_animal", "shared_farm", "inventory_related", "production_overhead"):
        expenses_by_behavior.setdefault(behavior, ZERO)

    # --- Filas por cerdo (animales con movimiento en el período) ---
    if animal_id:
        animal = db.get(Animal, animal_id)
        if animal is None:
            raise AppError("animal_not_found", "Cerdo no encontrado.", 404)
        animal_rows = [animal]
    else:
        involved_ids = set(feeding_by_animal) | set(direct_by_animal) | set(shared_by_animal)
        animal_rows = (
            db.scalars(
                select(Animal).where(Animal.id.in_(involved_ids)).order_by(Animal.code)
            ).all()
            if involved_ids
            else []
        )

    by_animal = []
    for animal in animal_rows:
        feeding_cost = _quantize(feeding_by_animal.get(animal.id, ZERO))
        direct_cost = _quantize(direct_by_animal.get(animal.id, ZERO))
        shared_cost = _quantize(shared_by_animal.get(animal.id, ZERO))
        by_animal.append(
            {
                "animal_id": animal.id,
                "animal_code": animal.code,
                "feeding_cost_hnl": feeding_cost,
                "direct_expense_hnl": direct_cost,
                "shared_expense_hnl": shared_cost,
                "total_hnl": _quantize(feeding_cost + direct_cost + shared_cost),
            }
        )

    by_stage = [
        {
            "stage_id": stage_id_row,
            "stage_name": stage_name,
            "feeding_cost_hnl": _quantize(amount),
        }
        for stage_id_row, stage_name, amount in feeding_by_stage_rows
    ]

    feeding_total = _quantize(sum((row["feeding_cost_hnl"] for row in by_animal), ZERO))
    direct_total = expenses_by_behavior["direct_animal"]
    expenses_total = _quantize(sum(expenses_by_behavior.values(), ZERO))
    animal_assigned_total = _quantize(sum((row["total_hnl"] for row in by_animal), ZERO))

    if animal_id:
        undistributed_total = ZERO
        # En vista de un cerdo el "grupo" resume sus costos asignados.
        group_total = animal_assigned_total
        shared_pending = False
    else:
        undistributed_total = _quantize(
            expenses_by_behavior["inventory_related"]
            + expenses_by_behavior["production_overhead"]
            + shared_unallocated
        )
        group_total = _quantize(animal_assigned_total + undistributed_total)
        shared_pending = shared_unallocated > ZERO

    return {
        "from_date": from_date,
        "to_date": to_date,
        "by_animal": by_animal,
        "by_stage": by_stage,
        "group": {
            "feeding_cost_hnl": feeding_total,
            "expenses_direct_animal_hnl": direct_total,
            "expenses_shared_farm_hnl": expenses_by_behavior["shared_farm"],
            "expenses_inventory_related_hnl": expenses_by_behavior["inventory_related"],
            "expenses_production_overhead_hnl": expenses_by_behavior["production_overhead"],
            "expenses_total_hnl": expenses_total,
            "animal_assigned_total_hnl": animal_assigned_total,
            "undistributed_total_hnl": undistributed_total,
            "total_hnl": group_total,
            "shared_pending_distribution": shared_pending,
        },
        "notes": list(REPORT_NOTES),
    }


def animal_feeding_costs(
    db: Session,
    animal_id: uuid.UUID,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    """Historial de costo de alimentación de un cerdo (solo registros vigentes)."""
    animal = db.get(Animal, animal_id)
    if animal is None:
        raise AppError("animal_not_found", "Cerdo no encontrado.", 404)

    conds = [
        FeedingRecord.status == "posted",
        FeedingRecordAnimal.animal_id == animal_id,
    ]
    if from_date:
        conds.append(FeedingRecord.feeding_date >= from_date)
    if to_date:
        conds.append(FeedingRecord.feeding_date <= to_date)

    rows = db.execute(
        select(
            FeedingRecord.id,
            FeedingRecord.feeding_date,
            FeedProduct.name,
            FeedingRecord.unit_cost_per_kg_snapshot,
            FeedingRecordAnimal.consumed_share_kg,
            FeedingRecordAnimal.cost_snapshot,
            FeedingRecordAnimal.stage_id_snapshot,
            FeedingStage.name,
        )
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .join(FeedProduct, FeedingRecord.feed_product_id == FeedProduct.id)
        .join(FeedingStage, FeedingRecordAnimal.stage_id_snapshot == FeedingStage.id, isouter=True)
        .where(*conds)
        .order_by(FeedingRecord.feeding_date.desc(), FeedingRecord.created_at.desc())
    ).all()

    items = []
    stage_totals: dict[uuid.UUID | None, Decimal] = {}
    stage_names: dict[uuid.UUID | None, str | None] = {}
    for row in rows:
        record_id, feeding_date, product_name, unit_cost, consumed, cost, stage_id, stage_name = row
        cost_value = _quantize(cost or ZERO)
        items.append(
            {
                "record_id": record_id,
                "feeding_date": feeding_date,
                "feed_product_name": product_name,
                "consumed_share_kg": consumed,
                "unit_cost_per_kg": unit_cost,
                "cost_snapshot": cost_value,
                "stage_id": stage_id,
                "stage_name": stage_name,
            }
        )
        stage_totals[stage_id] = _quantize(stage_totals.get(stage_id, ZERO) + cost_value)
        stage_names[stage_id] = stage_name

    ordered_stages = sorted(
        stage_totals.items(),
        key=lambda item: (stage_names.get(item[0]) is None, stage_names.get(item[0]) or ""),
    )
    by_stage = [
        {
            "stage_id": stage_key,
            "stage_name": stage_names.get(stage_key),
            "feeding_cost_hnl": amount,
        }
        for stage_key, amount in ordered_stages
    ]

    return {
        "animal_id": animal.id,
        "animal_code": animal.code,
        "from_date": from_date,
        "to_date": to_date,
        "total_consumed_kg": _quantize(sum((i["consumed_share_kg"] for i in items), ZERO)),
        "total_cost_hnl": _quantize(sum((i["cost_snapshot"] for i in items), ZERO)),
        "items": items,
        "by_stage": by_stage,
    }

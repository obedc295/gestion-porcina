from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import distinct, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.models.animal import Animal
from app.models.expense import Expense, ExpenseAllocation, ExpenseCategory
from app.models.feeding import FeedingStage
from app.models.feeding_record import FeedingRecord, FeedingRecordAnimal
from app.models.ingredient import IngredientPurchase, IngredientPurchaseLine, Supplier
from app.models.production import FeedProduct, ProductionBatch, ProductionBatchLine
from app.services.production import BAG_SIZE_KG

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
    (
        "Los datos incompletos (sin etapa o sin costo congelado) se cuentan en "
        "data_flags; no se estiman ni se sustituyen con valores actuales."
    ),
]

# Notas comunes de los reportes de consumo (solo registros vigentes).
NOTES_CONSUMPTION = [
    (
        "Valores reales: solo registros de alimentación vigentes (posted) con sus "
        "snapshots de cantidad y costo; no se incluyen raciones planificadas ni "
        "consumos estimados."
    ),
    "consumo = entregado − sobrante por asignación (docs/06 §5).",
    (
        "El costo usa el costo unitario congelado al registrar el consumo "
        "(docs/06 §9); no se suma el costo de ingredientes ni de fabricación."
    ),
    (
        "Los datos incompletos (sin etapa o sin costo congelado) se contabilizan en "
        "data_flags; no se estiman ni se completan con valores actuales."
    ),
]

NOTES_PRODUCTION_COST = [
    (
        "Valores reales: snapshots históricos de cada lote vigente; los cambios "
        "posteriores de precio o receta no los alteran (docs/06 §8)."
    ),
    (
        "costo por saco de 100 lb registrado = costo/kg × 45.359237, calculado al "
        "momento de fabricar."
    ),
    (
        "El promedio ponderado del período es un cálculo derivado: "
        "Σ costo total ÷ Σ kg reales × 45.359237."
    ),
]

NOTES_INGREDIENT_COSTS = [
    (
        "Valores reales: líneas de fabricación congeladas (cantidad × precio "
        "unitario vigente al fabricar) de lotes vigentes (docs/06 §8)."
    ),
    (
        "Este reporte muestra el costo de ingredientes dentro de la fabricación; "
        "no es el flujo de compras de insumos ni el costo de concentrado consumido "
        "(ver costo de alimentación), para evitar doble conteo (docs/06 §11)."
    ),
    (
        "El costo promedio por kg de cada ingrediente es un cálculo derivado del "
        "período (costo ÷ cantidad)."
    ),
]

NOTES_FEEDING_COST = [
    (
        "Valores reales: costo congelado por asignación de los registros vigentes "
        "(posted); los cambios posteriores de precio no lo alteran."
    ),
    (
        "No se suma el costo de ingredientes de fabricación ni el de las compras: "
        "sería doble conteo (docs/06 §9)."
    ),
    (
        "Los datos incompletos (sin costo congelado) se contabilizan en data_flags "
        "y se excluyen del total; no se estiman."
    ),
]

NOTES_EXPENSES_BY_CATEGORY = [
    "Valores reales: gastos vigentes (posted) del período; los anulados no se incluyen.",
    (
        "Cada categoría conserva su comportamiento de costo registrado "
        "(direct_animal, shared_farm, inventory_related, production_overhead)."
    ),
    (
        "La suma por categoría y la suma por mes parten de los mismos registros y "
        "coinciden con el total general."
    ),
]

NOTES_COMPARISON = [
    (
        "Valores reales por cerdo: alimentación congelada + gastos directos + "
        "porción compartida (D-008); el grupo incluye además lo sin distribuir "
        "(sin doble conteo)."
    ),
    (
        "Promedios, diferencias y porcentajes son cálculos derivados de estos datos "
        "registrados; no representan valores estimados de producción."
    ),
    "Los animales sin registros en el período no aparecen en la comparación.",
    (
        "Los datos incompletos (sin etapa o sin costo congelado) se contabilizan en "
        "data_flags; no se estiman."
    ),
]

NOTES_HISTORY = [
    (
        "Historial de registros reales: alimentación, compras y gastos (vigentes y "
        "anulados, con su estado); nada se borra físicamente."
    ),
    (
        "El monto de alimentación es la suma de los costos congelados de sus "
        "asignaciones; cuando no hay costo congelado el monto queda vacío y la fila "
        "se cuenta en data_flags."
    ),
    (
        "Para totales de consumo y costos usa los reportes específicos, que incluyen "
        "solo registros vigentes; este historial incluye también los anulados."
    ),
    "No se incluyen estimaciones ni raciones planificadas.",
]


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Q4)


def _sum_decimal(values: list[Decimal]) -> Decimal:
    return _quantize(sum(values, ZERO))


def _validate_period(from_date: date | None, to_date: date | None) -> None:
    if from_date and to_date and from_date > to_date:
        raise AppError(
            "invalid_period",
            "El inicio del período no puede ser posterior al fin.",
            status_code=422,
            details=[{"field": "from_date", "message": "Fecha de inicio posterior al fin."}],
        )


def _produced_at_bounds(
    from_date: date | None, to_date: date | None
) -> tuple[datetime | None, datetime | None]:
    """Límites absolutos (zona horaria de la granja) para filtrar `produced_at`.

    Semidiario: `[inicio 00:00 local, fin+1 00:00 local)` para que la fecha local
    de fabricación coincida con el filtro del usuario.
    """
    tz = ZoneInfo(get_settings().app_timezone)
    lower = None
    upper = None
    if from_date:
        lower = datetime(from_date.year, from_date.month, from_date.day, tzinfo=tz)
    if to_date:
        end = to_date + timedelta(days=1)
        upper = datetime(end.year, end.month, end.day, tzinfo=tz)
    return lower, upper


def _feeding_flags(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict[str, int]:
    """Cuenta asignaciones de alimentación vigentes sin etapa/costo congelado."""
    conds: list[Any] = [FeedingRecord.status == "posted"]
    if from_date:
        conds.append(FeedingRecord.feeding_date >= from_date)
    if to_date:
        conds.append(FeedingRecord.feeding_date <= to_date)
    if animal_id:
        conds.append(FeedingRecordAnimal.animal_id == animal_id)
    if stage_id:
        conds.append(FeedingRecordAnimal.stage_id_snapshot == stage_id)

    row = db.execute(
        select(
            func.count().filter(FeedingRecordAnimal.stage_id_snapshot.is_(None)),
            func.count().filter(FeedingRecordAnimal.cost_snapshot.is_(None)),
        )
        .select_from(FeedingRecordAnimal)
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .where(*conds)
    ).one()
    return {"rows_without_stage": int(row[0] or 0), "rows_without_cost": int(row[1] or 0)}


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
        "data_flags": _feeding_flags(
            db, from_date=from_date, to_date=to_date, animal_id=animal_id, stage_id=stage_id
        ),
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


# ---------------------------------------------------------------------------
# 1. Consumo diario
# ---------------------------------------------------------------------------


def consumption_daily_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict:
    """Consumo real por día (solo registros vigentes, agrupado por fecha)."""
    _validate_period(from_date, to_date)
    conds = _consumption_conds(from_date, to_date, animal_id, stage_id)

    rows = db.execute(
        select(
            FeedingRecord.feeding_date,
            func.coalesce(func.sum(FeedingRecordAnimal.delivered_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.leftover_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.consumed_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
            func.count().filter(FeedingRecordAnimal.cost_snapshot.is_(None)),
        )
        .select_from(FeedingRecordAnimal)
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .where(*conds)
        .group_by(FeedingRecord.feeding_date)
        .order_by(FeedingRecord.feeding_date)
    ).all()

    items = [
        {
            "feeding_date": row[0],
            "delivered_kg": _quantize(row[1]),
            "leftover_kg": _quantize(row[2]),
            "consumed_kg": _quantize(row[3]),
            "cost_hnl": _quantize(row[4]),
            "missing_cost_allocations": int(row[5] or 0),
        }
        for row in rows
    ]
    return {
        "from_date": from_date,
        "to_date": to_date,
        "items": items,
        "totals": {
            "delivered_kg": _sum_decimal([i["delivered_kg"] for i in items]),
            "leftover_kg": _sum_decimal([i["leftover_kg"] for i in items]),
            "consumed_kg": _sum_decimal([i["consumed_kg"] for i in items]),
            "cost_hnl": _sum_decimal([i["cost_hnl"] for i in items]),
            "missing_cost_allocations": sum(i["missing_cost_allocations"] for i in items),
        },
        "data_flags": _feeding_flags(
            db, from_date=from_date, to_date=to_date, animal_id=animal_id, stage_id=stage_id
        ),
        "notes": list(NOTES_CONSUMPTION),
    }


def _consumption_conds(
    from_date: date | None,
    to_date: date | None,
    animal_id: uuid.UUID | None,
    stage_id: uuid.UUID | None,
) -> list[Any]:
    conds: list[Any] = [FeedingRecord.status == "posted"]
    if from_date:
        conds.append(FeedingRecord.feeding_date >= from_date)
    if to_date:
        conds.append(FeedingRecord.feeding_date <= to_date)
    if animal_id:
        conds.append(FeedingRecordAnimal.animal_id == animal_id)
    if stage_id:
        conds.append(FeedingRecordAnimal.stage_id_snapshot == stage_id)
    return conds


# ---------------------------------------------------------------------------
# 2. Consumo por cerdo
# ---------------------------------------------------------------------------


def consumption_by_animal_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict:
    """Consumo real por cerdo con días alimentados del período."""
    _validate_period(from_date, to_date)
    conds = _consumption_conds(from_date, to_date, animal_id, stage_id)

    rows = db.execute(
        select(
            FeedingRecordAnimal.animal_id,
            Animal.code,
            func.coalesce(func.sum(FeedingRecordAnimal.delivered_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.consumed_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
            func.count(distinct(FeedingRecord.feeding_date)),
            func.count().filter(FeedingRecordAnimal.cost_snapshot.is_(None)),
        )
        .select_from(FeedingRecordAnimal)
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .join(Animal, FeedingRecordAnimal.animal_id == Animal.id)
        .where(*conds)
        .group_by(FeedingRecordAnimal.animal_id, Animal.code)
        .order_by(Animal.code)
    ).all()

    items = [
        {
            "animal_id": row[0],
            "animal_code": row[1],
            "delivered_kg": _quantize(row[2]),
            "consumed_kg": _quantize(row[3]),
            "cost_hnl": _quantize(row[4]),
            "feeding_days": int(row[5] or 0),
            "missing_cost_allocations": int(row[6] or 0),
        }
        for row in rows
    ]
    return {
        "from_date": from_date,
        "to_date": to_date,
        "items": items,
        "totals": {
            "delivered_kg": _sum_decimal([i["delivered_kg"] for i in items]),
            "consumed_kg": _sum_decimal([i["consumed_kg"] for i in items]),
            "cost_hnl": _sum_decimal([i["cost_hnl"] for i in items]),
            "animal_count": len(items),
        },
        "data_flags": _feeding_flags(
            db, from_date=from_date, to_date=to_date, animal_id=animal_id, stage_id=stage_id
        ),
        "notes": list(NOTES_CONSUMPTION),
    }


# ---------------------------------------------------------------------------
# 3. Consumo por etapa
# ---------------------------------------------------------------------------


def consumption_by_stage_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict:
    """Consumo real agrupado por etapa congelada en el registro."""
    _validate_period(from_date, to_date)
    conds = _consumption_conds(from_date, to_date, animal_id, stage_id)

    rows = db.execute(
        select(
            FeedingRecordAnimal.stage_id_snapshot,
            FeedingStage.name,
            func.count(distinct(FeedingRecordAnimal.animal_id)),
            func.coalesce(func.sum(FeedingRecordAnimal.consumed_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
        )
        .select_from(FeedingRecordAnimal)
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .join(
            FeedingStage,
            FeedingRecordAnimal.stage_id_snapshot == FeedingStage.id,
            isouter=True,
        )
        .where(*conds)
        .group_by(FeedingRecordAnimal.stage_id_snapshot, FeedingStage.name)
        .order_by(FeedingStage.name.asc().nulls_last())
    ).all()

    items = [
        {
            "stage_id": row[0],
            "stage_name": row[1],
            "animal_count": int(row[2] or 0),
            "consumed_kg": _quantize(row[3]),
            "cost_hnl": _quantize(row[4]),
        }
        for row in rows
    ]
    return {
        "from_date": from_date,
        "to_date": to_date,
        "items": items,
        "totals": {
            "consumed_kg": _sum_decimal([i["consumed_kg"] for i in items]),
            "cost_hnl": _sum_decimal([i["cost_hnl"] for i in items]),
            "stage_count": len(items),
        },
        "data_flags": _feeding_flags(
            db, from_date=from_date, to_date=to_date, animal_id=animal_id, stage_id=stage_id
        ),
        "notes": list(NOTES_CONSUMPTION),
    }


# ---------------------------------------------------------------------------
# 4. Consumo del grupo
# ---------------------------------------------------------------------------


def group_consumption_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict:
    """Totales del grupo: entregado, sobrante, consumo y costo del período."""
    _validate_period(from_date, to_date)
    conds = _consumption_conds(from_date, to_date, animal_id, stage_id)

    row = db.execute(
        select(
            func.coalesce(func.sum(FeedingRecordAnimal.delivered_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.leftover_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.consumed_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
            func.count(distinct(FeedingRecord.id)),
            func.count(distinct(FeedingRecordAnimal.animal_id)),
            func.count(distinct(FeedingRecord.feeding_date)),
            func.count().filter(FeedingRecordAnimal.cost_snapshot.is_(None)),
        )
        .select_from(FeedingRecordAnimal)
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .where(*conds)
    ).one()

    return {
        "from_date": from_date,
        "to_date": to_date,
        "totals": {
            "delivered_kg": _quantize(row[0]),
            "leftover_kg": _quantize(row[1]),
            "consumed_kg": _quantize(row[2]),
            "cost_hnl": _quantize(row[3]),
            "record_count": int(row[4] or 0),
            "animal_count": int(row[5] or 0),
            "feeding_day_count": int(row[6] or 0),
            "missing_cost_allocations": int(row[7] or 0),
        },
        "data_flags": _feeding_flags(
            db, from_date=from_date, to_date=to_date, animal_id=animal_id, stage_id=stage_id
        ),
        "notes": list(NOTES_CONSUMPTION),
    }


# ---------------------------------------------------------------------------
# 5. Costo de fabricación por saco de 100 lb
# ---------------------------------------------------------------------------


def production_cost_per_bag_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    """Costo histórico por lote, incluido el costo por saco de 100 lb."""
    _validate_period(from_date, to_date)
    conds: list[Any] = [ProductionBatch.status == "posted"]
    lower, upper = _produced_at_bounds(from_date, to_date)
    if lower:
        conds.append(ProductionBatch.produced_at >= lower)
    if upper:
        conds.append(ProductionBatch.produced_at < upper)

    batches = db.scalars(
        select(ProductionBatch)
        .options(selectinload(ProductionBatch.feed_product))
        .where(*conds)
        .order_by(ProductionBatch.produced_at.desc(), ProductionBatch.batch_code)
    ).all()

    items = [
        {
            "batch_id": batch.id,
            "batch_code": batch.batch_code,
            "produced_at": batch.produced_at,
            "feed_product_name": batch.feed_product.name if batch.feed_product else None,
            "actual_quantity_kg": batch.actual_quantity_kg,
            "bag_size_kg": batch.bag_size_kg,
            "bag_count": batch.bag_count,
            "ingredient_cost_hnl": batch.ingredient_cost_total,
            "overhead_hnl": batch.manufacturing_overhead_total,
            "total_cost_hnl": batch.total_cost,
            "cost_per_kg": batch.cost_per_kg,
            "cost_per_100lb_bag": batch.cost_per_100lb_bag,
        }
        for batch in batches
    ]
    total_kg = _sum_decimal([i["actual_quantity_kg"] for i in items])
    total_cost = _sum_decimal([i["total_cost_hnl"] for i in items])
    weighted_avg = None
    if total_kg > ZERO:
        weighted_avg = _quantize((total_cost / total_kg) * BAG_SIZE_KG)

    return {
        "from_date": from_date,
        "to_date": to_date,
        "items": items,
        "totals": {
            "batch_count": len(items),
            "actual_quantity_kg": total_kg,
            "total_cost_hnl": total_cost,
            "weighted_avg_cost_per_100lb_bag_hnl": weighted_avg,
        },
        "notes": list(NOTES_PRODUCTION_COST),
    }


# ---------------------------------------------------------------------------
# 6. Costo de ingredientes (fabricación)
# ---------------------------------------------------------------------------


def ingredient_costs_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    """Costo de ingredientes consumidos en lotes vigentes del período."""
    _validate_period(from_date, to_date)
    conds: list[Any] = [ProductionBatch.status == "posted"]
    lower, upper = _produced_at_bounds(from_date, to_date)
    if lower:
        conds.append(ProductionBatch.produced_at >= lower)
    if upper:
        conds.append(ProductionBatch.produced_at < upper)

    rows = db.execute(
        select(
            ProductionBatchLine.ingredient_id,
            ProductionBatchLine.ingredient_name_snapshot,
            func.coalesce(func.sum(ProductionBatchLine.quantity_kg), ZERO),
            func.coalesce(func.sum(ProductionBatchLine.line_cost), ZERO),
        )
        .join(ProductionBatch, ProductionBatchLine.production_batch_id == ProductionBatch.id)
        .where(*conds)
        .group_by(ProductionBatchLine.ingredient_id, ProductionBatchLine.ingredient_name_snapshot)
        .order_by(ProductionBatchLine.ingredient_name_snapshot)
    ).all()

    batch_count = int(
        db.scalar(
            select(func.count(distinct(ProductionBatch.id)))
            .join(
                ProductionBatchLine,
                ProductionBatchLine.production_batch_id == ProductionBatch.id,
            )
            .where(*conds)
        )
        or 0
    )

    items = []
    for ingredient_id, name, quantity, cost in rows:
        qty = _quantize(quantity)
        cost_value = _quantize(cost)
        items.append(
            {
                "ingredient_id": ingredient_id,
                "ingredient_name": name,
                "quantity_kg": qty,
                "cost_hnl": cost_value,
                "avg_unit_cost_hnl_per_kg": (_quantize(cost_value / qty) if qty > ZERO else None),
            }
        )

    return {
        "from_date": from_date,
        "to_date": to_date,
        "items": items,
        "totals": {
            "batch_count": batch_count,
            "quantity_kg": _sum_decimal([i["quantity_kg"] for i in items]),
            "cost_hnl": _sum_decimal([i["cost_hnl"] for i in items]),
        },
        "notes": list(NOTES_INGREDIENT_COSTS),
    }


# ---------------------------------------------------------------------------
# 7. Costo de alimentación por cerdo
# ---------------------------------------------------------------------------


def feeding_cost_by_animal_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict:
    """Costo de concentrado consumido por cerdo (solo registros vigentes)."""
    _validate_period(from_date, to_date)
    conds = _consumption_conds(from_date, to_date, animal_id, stage_id)

    rows = db.execute(
        select(
            FeedingRecordAnimal.animal_id,
            Animal.code,
            func.coalesce(func.sum(FeedingRecordAnimal.consumed_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
            func.count().filter(FeedingRecordAnimal.cost_snapshot.is_(None)),
        )
        .select_from(FeedingRecordAnimal)
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .join(Animal, FeedingRecordAnimal.animal_id == Animal.id)
        .where(*conds)
        .group_by(FeedingRecordAnimal.animal_id, Animal.code)
        .order_by(Animal.code)
    ).all()

    items = [
        {
            "animal_id": row[0],
            "animal_code": row[1],
            "consumed_kg": _quantize(row[2]),
            "cost_hnl": _quantize(row[3]),
            "missing_cost_allocations": int(row[4] or 0),
        }
        for row in rows
    ]
    return {
        "from_date": from_date,
        "to_date": to_date,
        "items": items,
        "totals": {
            "consumed_kg": _sum_decimal([i["consumed_kg"] for i in items]),
            "cost_hnl": _sum_decimal([i["cost_hnl"] for i in items]),
            "animal_count": len(items),
        },
        "data_flags": _feeding_flags(
            db, from_date=from_date, to_date=to_date, animal_id=animal_id, stage_id=stage_id
        ),
        "notes": list(NOTES_FEEDING_COST),
    }


# ---------------------------------------------------------------------------
# 8. Costo por etapa
# ---------------------------------------------------------------------------


def cost_by_stage_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict:
    """Costo de alimentación agrupado por etapa congelada en el registro."""
    _validate_period(from_date, to_date)
    conds = _consumption_conds(from_date, to_date, animal_id, stage_id)

    rows = db.execute(
        select(
            FeedingRecordAnimal.stage_id_snapshot,
            FeedingStage.name,
            func.count(distinct(FeedingRecordAnimal.animal_id)),
            func.coalesce(func.sum(FeedingRecordAnimal.consumed_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
        )
        .select_from(FeedingRecordAnimal)
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .join(
            FeedingStage,
            FeedingRecordAnimal.stage_id_snapshot == FeedingStage.id,
            isouter=True,
        )
        .where(*conds)
        .group_by(FeedingRecordAnimal.stage_id_snapshot, FeedingStage.name)
        .order_by(FeedingStage.name.asc().nulls_last())
    ).all()

    items = [
        {
            "stage_id": row[0],
            "stage_name": row[1],
            "animal_count": int(row[2] or 0),
            "consumed_kg": _quantize(row[3]),
            "cost_hnl": _quantize(row[4]),
        }
        for row in rows
    ]
    return {
        "from_date": from_date,
        "to_date": to_date,
        "items": items,
        "totals": {
            "consumed_kg": _sum_decimal([i["consumed_kg"] for i in items]),
            "cost_hnl": _sum_decimal([i["cost_hnl"] for i in items]),
            "stage_count": len(items),
        },
        "data_flags": _feeding_flags(
            db, from_date=from_date, to_date=to_date, animal_id=animal_id, stage_id=stage_id
        ),
        "notes": list(NOTES_FEEDING_COST),
    }


# ---------------------------------------------------------------------------
# 10. Gastos por categoría y período
# ---------------------------------------------------------------------------


def expenses_by_category_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    category_id: uuid.UUID | None = None,
) -> dict:
    """Gastos vigentes agrupados por categoría y por mes de la granja."""
    _validate_period(from_date, to_date)
    conds: list[Any] = [Expense.status == "posted"]
    if from_date:
        conds.append(Expense.expense_date >= from_date)
    if to_date:
        conds.append(Expense.expense_date <= to_date)
    if category_id:
        conds.append(Expense.category_id == category_id)

    rows = db.execute(
        select(
            ExpenseCategory.id,
            ExpenseCategory.name,
            ExpenseCategory.cost_behavior,
            func.count(Expense.id),
            func.coalesce(func.sum(Expense.amount), ZERO),
        )
        .join(ExpenseCategory, Expense.category_id == ExpenseCategory.id)
        .where(*conds)
        .group_by(ExpenseCategory.id, ExpenseCategory.name, ExpenseCategory.cost_behavior)
        .order_by(ExpenseCategory.name)
    ).all()

    month_label = func.to_char(Expense.expense_date, "YYYY-MM").label("month")
    month_rows = db.execute(
        select(
            month_label,
            func.count(Expense.id),
            func.coalesce(func.sum(Expense.amount), ZERO),
        )
        .where(*conds)
        .group_by(month_label)
        .order_by(month_label)
    ).all()

    items = [
        {
            "category_id": row[0],
            "category_name": row[1],
            "cost_behavior": row[2],
            "expense_count": int(row[3]),
            "total_hnl": _quantize(row[4]),
        }
        for row in rows
    ]
    by_month = [
        {"month": row[0], "expense_count": int(row[1]), "total_hnl": _quantize(row[2])}
        for row in month_rows
    ]

    return {
        "from_date": from_date,
        "to_date": to_date,
        "items": items,
        "by_month": by_month,
        "totals": {
            "expense_count": sum(i["expense_count"] for i in items),
            "total_hnl": _sum_decimal([i["total_hnl"] for i in items]),
        },
        "notes": list(NOTES_EXPENSES_BY_CATEGORY),
    }


# ---------------------------------------------------------------------------
# 11. Comparaciones entre cerdos y grupos
# ---------------------------------------------------------------------------


def comparison_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict:
    """Compara el costo de cada cerdo contra el promedio y el total del grupo.

    Reutiliza `animal_costs_report` para garantizar la misma conciliación
    (alimentación + directos + compartido por cerdo; grupo con sin distribuir).
    """
    base = animal_costs_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )
    group = base["group"]
    assigned_total = group["animal_assigned_total_hnl"]
    animal_count = len(base["by_animal"])
    average = _quantize(assigned_total / animal_count) if animal_count else ZERO

    rows = []
    for row in base["by_animal"]:
        total = row["total_hnl"]
        percent = None
        if assigned_total > ZERO:
            percent = (total / assigned_total * 100).quantize(Decimal("0.01"))
        rows.append(
            {
                "animal_id": row["animal_id"],
                "animal_code": row["animal_code"],
                "consumed_kg": ZERO,  # se completa abajo
                "feeding_cost_hnl": row["feeding_cost_hnl"],
                "direct_expense_hnl": row["direct_expense_hnl"],
                "shared_expense_hnl": row["shared_expense_hnl"],
                "total_cost_hnl": total,
                "diff_vs_average_hnl": _quantize(total - average),
                "percent_of_group_total": percent,
            }
        )

    # Consumo en kg por cerdo (mismo filtro) para la comparación.
    consumption = consumption_by_animal_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )
    consumed_by_animal = {item["animal_id"]: item["consumed_kg"] for item in consumption["items"]}
    for row in rows:
        row["consumed_kg"] = consumed_by_animal.get(row["animal_id"], ZERO)

    return {
        "from_date": from_date,
        "to_date": to_date,
        "rows": rows,
        "group": {
            "animal_count": animal_count,
            "animals_assigned_total_hnl": assigned_total,
            "undistributed_hnl": group["undistributed_total_hnl"],
            "total_hnl": group["total_hnl"],
            "average_per_animal_hnl": average,
        },
        "data_flags": base["data_flags"],
        "notes": list(NOTES_COMPARISON),
    }


# ---------------------------------------------------------------------------
# 12. Historial de alimentación, compras y gastos
# ---------------------------------------------------------------------------


def history_report(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    entry_type: str | None = None,
    animal_id: uuid.UUID | None = None,
    category_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    """Historial unificado de alimentación, compras y gastos (vigentes y anulados).

    - `animal_id` aplica a alimentación y gastos; excluye compras (no se
      asignan a cerdos) y lo indica en las notas.
    - `category_id` aplica solo a gastos.
    """
    _validate_period(from_date, to_date)
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)

    entries: list[dict] = []
    flags = {"rows_without_stage": 0, "rows_without_cost": 0}

    if entry_type in (None, "feeding") and category_id is None:
        feeding_conds: list[Any] = []
        if from_date:
            feeding_conds.append(FeedingRecord.feeding_date >= from_date)
        if to_date:
            feeding_conds.append(FeedingRecord.feeding_date <= to_date)
        if animal_id:
            feeding_conds.append(FeedingRecordAnimal.animal_id == animal_id)

        feeding_rows = db.execute(
            select(
                FeedingRecord.id,
                FeedingRecord.feeding_date,
                FeedingRecord.record_mode,
                FeedProduct.name,
                FeedingRecord.quantity_consumed_kg,
                FeedingRecord.status,
                func.count(FeedingRecordAnimal.cost_snapshot),
                func.sum(FeedingRecordAnimal.cost_snapshot),
            )
            .select_from(FeedingRecord)
            .join(FeedProduct, FeedingRecord.feed_product_id == FeedProduct.id)
            .join(
                FeedingRecordAnimal,
                FeedingRecordAnimal.feeding_record_id == FeedingRecord.id,
                isouter=True,
            )
            .where(*feeding_conds)
            .group_by(
                FeedingRecord.id,
                FeedingRecord.feeding_date,
                FeedingRecord.record_mode,
                FeedProduct.name,
                FeedingRecord.quantity_consumed_kg,
                FeedingRecord.status,
            )
        ).all()
        for row in feeding_rows:
            cost_count = int(row[6] or 0)
            cost_sum = row[7]
            entries.append(
                {
                    "entry_date": row[1],
                    "entry_type": "feeding",
                    "reference": row[3],
                    "detail": ("Registro grupal" if row[2] == "group" else "Registro individual"),
                    "quantity_kg": _quantize(row[4]),
                    "amount_hnl": _quantize(cost_sum) if cost_count > 0 else None,
                    "status": row[5],
                    "entity_id": row[0],
                }
            )
        # Flags del alcance de alimentación (mismas condiciones).
        flag_row = db.execute(
            select(
                func.count().filter(FeedingRecordAnimal.stage_id_snapshot.is_(None)),
                func.count().filter(FeedingRecordAnimal.cost_snapshot.is_(None)),
            )
            .select_from(FeedingRecordAnimal)
            .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
            .where(*feeding_conds)
        ).one()
        flags = {
            "rows_without_stage": int(flag_row[0] or 0),
            "rows_without_cost": int(flag_row[1] or 0),
        }

    if entry_type in (None, "purchase") and animal_id is None:
        purchase_conds: list[Any] = []
        if from_date:
            purchase_conds.append(IngredientPurchase.purchase_date >= from_date)
        if to_date:
            purchase_conds.append(IngredientPurchase.purchase_date <= to_date)
        if category_id:
            # Las compras no tienen categoría de gasto: se excluyen.
            purchase_conds.append(IngredientPurchase.id.is_(None))

        purchase_rows = db.execute(
            select(
                IngredientPurchase.id,
                IngredientPurchase.purchase_date,
                IngredientPurchase.reference,
                Supplier.name,
                IngredientPurchase.status,
                IngredientPurchase.total_cost,
                func.count(IngredientPurchaseLine.id),
                func.coalesce(func.sum(IngredientPurchaseLine.quantity_kg), ZERO),
            )
            .select_from(IngredientPurchase)
            .join(Supplier, IngredientPurchase.supplier_id == Supplier.id, isouter=True)
            .join(
                IngredientPurchaseLine,
                IngredientPurchaseLine.purchase_id == IngredientPurchase.id,
                isouter=True,
            )
            .where(*purchase_conds)
            .group_by(
                IngredientPurchase.id,
                IngredientPurchase.purchase_date,
                IngredientPurchase.reference,
                Supplier.name,
                IngredientPurchase.status,
                IngredientPurchase.total_cost,
            )
        ).all()
        for row in purchase_rows:
            line_count = int(row[6] or 0)
            entries.append(
                {
                    "entry_date": row[1],
                    "entry_type": "purchase",
                    "reference": row[2] or row[3],
                    "detail": (
                        f"{line_count} ingrediente(s)" if line_count else "Compra sin líneas"
                    ),
                    "quantity_kg": _quantize(row[7]),
                    "amount_hnl": _quantize(row[5]),
                    "status": row[4],
                    "entity_id": row[0],
                }
            )

    if entry_type in (None, "expense"):
        expense_conds: list[Any] = []
        if from_date:
            expense_conds.append(Expense.expense_date >= from_date)
        if to_date:
            expense_conds.append(Expense.expense_date <= to_date)
        if category_id:
            expense_conds.append(Expense.category_id == category_id)
        if animal_id:
            expense_conds.append(
                or_(
                    Expense.animal_id == animal_id,
                    Expense.id.in_(
                        select(ExpenseAllocation.expense_id).where(
                            ExpenseAllocation.animal_id == animal_id
                        )
                    ),
                )
            )

        expense_rows = db.execute(
            select(
                Expense.id,
                Expense.expense_date,
                ExpenseCategory.name,
                Expense.description,
                Expense.amount,
                Expense.status,
            )
            .join(ExpenseCategory, Expense.category_id == ExpenseCategory.id)
            .where(*expense_conds)
        ).all()
        for row in expense_rows:
            entries.append(
                {
                    "entry_date": row[1],
                    "entry_type": "expense",
                    "reference": row[2],
                    "detail": row[3],
                    "quantity_kg": None,
                    "amount_hnl": _quantize(row[4]),
                    "status": row[5],
                    "entity_id": row[0],
                }
            )

    type_rank = {"feeding": 0, "purchase": 1, "expense": 2}
    entries.sort(
        key=lambda item: (
            -item["entry_date"].toordinal(),
            type_rank[item["entry_type"]],
            str(item["entity_id"]),
        )
    )

    totals = {}
    for kind in ("feeding", "purchase", "expense"):
        kind_entries = [e for e in entries if e["entry_type"] == kind]
        amounts = [e["amount_hnl"] for e in kind_entries if e["amount_hnl"] is not None]
        totals[kind] = {
            "count": len(kind_entries),
            "amount_hnl": _sum_decimal(amounts),
        }

    total = len(entries)
    start = (page - 1) * page_size
    page_items = entries[start : start + page_size]

    notes = list(NOTES_HISTORY)
    if animal_id is not None:
        notes.append(
            "Filtro por cerdo: aplica a alimentación y gastos; las compras se "
            "excluyen porque no se asignan a animales."
        )
    if category_id is not None:
        notes.append(
            "Filtro por categoría: aplica solo a gastos; alimentación y compras se excluyen."
        )

    items = []
    for entry in page_items:
        item = {key: value for key, value in entry.items() if not key.startswith("_")}
        items.append(item)

    return {
        "from_date": from_date,
        "to_date": to_date,
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": items,
        "totals": totals,
        "data_flags": flags,
        "notes": notes,
    }

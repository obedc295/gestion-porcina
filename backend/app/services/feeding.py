from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.models.animal import Animal, AnimalStageAssignment
from app.models.feeding import FeedingProgram, FeedingStage
from app.models.feeding_record import FeedingRecord, FeedingRecordAnimal
from app.models.production import FeedProduct
from app.models.recipe import Recipe
from app.schemas.feeding import (
    FeedingProgramCreate,
    FeedingProgramUpdate,
    FeedingRecordCreate,
    FeedingStageCreate,
    FeedingStageUpdate,
)
from app.services import inventory as inventory_service

ZERO = Decimal("0")
Q4 = Decimal("0.0001")
MAX_PAGE_SIZE = 100


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Q4)


def _today() -> date:
    return datetime.now(ZoneInfo(get_settings().app_timezone)).date()


def _now() -> datetime:
    return datetime.now(ZoneInfo(get_settings().app_timezone))


# ---------------------------------------------------------------------------
# Programas y etapas
# ---------------------------------------------------------------------------


def _program_to_dict(program: FeedingProgram) -> dict:
    return {
        "id": program.id,
        "name": program.name,
        "description": program.description,
        "effective_from": program.effective_from,
        "effective_to": program.effective_to,
        "is_active": program.is_active,
        "stages": [
            {
                "id": stage.id,
                "program_id": stage.program_id,
                "name": stage.name,
                "sort_order": stage.sort_order,
                "start_age_day": stage.start_age_day,
                "end_age_day": stage.end_age_day,
                "daily_ration_kg_per_animal": stage.daily_ration_kg_per_animal,
                "ration_type": stage.ration_type,
                "production_purpose": stage.production_purpose,
                "recipe_id": stage.recipe_id,
                "is_active": stage.is_active,
                "created_at": stage.created_at,
                "updated_at": stage.updated_at,
            }
            for stage in sorted(program.stages, key=lambda item: (item.sort_order, item.name))
        ],
        "created_at": program.created_at,
        "updated_at": program.updated_at,
    }


def _load_program(db: Session, program_id: uuid.UUID) -> FeedingProgram:
    program = db.scalar(
        select(FeedingProgram)
        .options(selectinload(FeedingProgram.stages))
        .where(FeedingProgram.id == program_id)
        .execution_options(populate_existing=True)
    )
    if program is None:
        raise AppError("feeding_program_not_found", "Programa de alimentación no encontrado.", 404)
    return program


def get_active_program(db: Session) -> FeedingProgram | None:
    return db.scalar(
        select(FeedingProgram)
        .options(selectinload(FeedingProgram.stages))
        .where(FeedingProgram.is_active.is_(True))
        .order_by(FeedingProgram.effective_from.desc())
        .limit(1)
    )


def list_programs(db: Session) -> list[dict]:
    programs = db.scalars(
        select(FeedingProgram)
        .options(selectinload(FeedingProgram.stages))
        .order_by(FeedingProgram.effective_from.desc(), FeedingProgram.created_at)
    ).all()
    return [_program_to_dict(program) for program in programs]


def get_program(db: Session, program_id: uuid.UUID) -> dict:
    return _program_to_dict(_load_program(db, program_id))


def create_program(db: Session, payload: FeedingProgramCreate) -> dict:
    if payload.effective_to and payload.effective_to < payload.effective_from:
        raise AppError(
            "invalid_effective_range",
            "La fecha final no puede ser anterior a la fecha inicial.",
            status_code=422,
        )
    program = FeedingProgram(
        name=payload.name,
        description=payload.description,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        is_active=False,
    )
    db.add(program)
    db.commit()
    return get_program(db, program.id)


def update_program(db: Session, program_id: uuid.UUID, payload: FeedingProgramUpdate) -> dict:
    program = _load_program(db, program_id)
    data = payload.model_dump(exclude_unset=True)
    effective_from = data.get("effective_from", program.effective_from)
    effective_to = data.get("effective_to", program.effective_to)
    if effective_to and effective_to < effective_from:
        raise AppError(
            "invalid_effective_range",
            "La fecha final no puede ser anterior a la fecha inicial.",
            status_code=422,
        )
    for field, value in data.items():
        setattr(program, field, value)
    db.commit()
    return get_program(db, program.id)


def activate_program(db: Session, program_id: uuid.UUID) -> dict:
    program = _load_program(db, program_id)
    db.execute(
        update(FeedingProgram).values(is_active=False).where(FeedingProgram.is_active.is_(True))
    )
    program.is_active = True
    db.commit()
    return get_program(db, program.id)


def _validate_stage_range(
    db: Session,
    program_id: uuid.UUID,
    start_age_day: int,
    end_age_day: int,
    production_purpose: str | None,
    exclude_stage_id: uuid.UUID | None = None,
) -> None:
    """Rechaza solapamientos ambiguos dentro del mismo programa.

    Dos etapas entran en conflicto solo si sus rangos de edad se solapan y
    tienen la misma aplicabilidad (misma finalidad, o ambas genéricas). Una
    etapa específica puede coexistir con una genérica: al resolver, la
    específica tiene prioridad para su finalidad (supuesto D-018).
    """
    if end_age_day <= start_age_day:
        raise AppError(
            "invalid_age_range",
            "El rango de etapa debe ser semiabierto: fin mayor que inicio.",
            status_code=422,
        )

    stmt = select(FeedingStage).where(
        FeedingStage.program_id == program_id,
        FeedingStage.is_active.is_(True),
    )
    if exclude_stage_id:
        stmt = stmt.where(FeedingStage.id != exclude_stage_id)
    siblings = db.scalars(stmt).all()

    for other in siblings:
        ranges_overlap = start_age_day < other.end_age_day and other.start_age_day < end_age_day
        same_applicability = other.production_purpose == production_purpose
        if ranges_overlap and same_applicability:
            purpose_label = production_purpose or "todas las finalidades"
            raise AppError(
                "stage_overlap",
                (
                    f"La etapa se solapa con '{other.name}' "
                    f"({other.start_age_day}–{other.end_age_day} días) para {purpose_label}. "
                    "Los rangos son semiabiertos [inicio, fin)."
                ),
                status_code=422,
                details=[
                    {
                        "field": "start_age_day",
                        "message": f"Conflicto con la etapa '{other.name}'.",
                    }
                ],
            )


def create_stage(db: Session, program_id: uuid.UUID, payload: FeedingStageCreate) -> dict:
    program = _load_program(db, program_id)
    if payload.recipe_id:
        recipe = db.get(Recipe, payload.recipe_id)
        if recipe is None:
            raise AppError("recipe_not_found", "Fórmula no encontrada.", status_code=404)
    if payload.is_active:
        _validate_stage_range(
            db,
            program.id,
            payload.start_age_day,
            payload.end_age_day,
            payload.production_purpose,
        )
    stage = FeedingStage(
        program_id=program.id,
        name=payload.name,
        sort_order=payload.sort_order,
        start_age_day=payload.start_age_day,
        end_age_day=payload.end_age_day,
        daily_ration_kg_per_animal=_quantize(payload.daily_ration_kg_per_animal),
        ration_type="planned_per_animal_per_day",
        production_purpose=payload.production_purpose,
        recipe_id=payload.recipe_id,
        is_active=payload.is_active,
    )
    db.add(stage)
    db.commit()
    return get_program(db, program.id)


def update_stage(db: Session, stage_id: uuid.UUID, payload: FeedingStageUpdate) -> dict:
    stage = db.get(FeedingStage, stage_id)
    if stage is None:
        raise AppError("feeding_stage_not_found", "Etapa no encontrada.", status_code=404)
    data = payload.model_dump(exclude_unset=True)

    start_age_day = data.get("start_age_day", stage.start_age_day)
    end_age_day = data.get("end_age_day", stage.end_age_day)
    production_purpose = (
        data["production_purpose"] if "production_purpose" in data else stage.production_purpose
    )
    is_active = data.get("is_active", stage.is_active)
    if "recipe_id" in data and data["recipe_id"]:
        recipe = db.get(Recipe, data["recipe_id"])
        if recipe is None:
            raise AppError("recipe_not_found", "Fórmula no encontrada.", status_code=404)

    if is_active:
        _validate_stage_range(
            db,
            stage.program_id,
            start_age_day,
            end_age_day,
            production_purpose,
            exclude_stage_id=stage.id,
        )

    for field, value in data.items():
        setattr(stage, field, value)
    if "daily_ration_kg_per_animal" in data and data["daily_ration_kg_per_animal"] is not None:
        stage.daily_ration_kg_per_animal = _quantize(data["daily_ration_kg_per_animal"])
    db.commit()
    return get_program(db, stage.program_id)


# ---------------------------------------------------------------------------
# Resolución de etapa de un animal en una fecha
# ---------------------------------------------------------------------------


def resolve_stage(db: Session, animal: Animal, on_date: date) -> tuple[FeedingStage | None, str]:
    """Devuelve la etapa del animal en `on_date` y su fuente.

    1. Asignación guardada que cubre la fecha (ventana semiabierta
       [started_on, ended_on)) tiene prioridad como override auditable.
    2. Cálculo por edad con las etapas del programa activo, filtradas por la
       finalidad del animal; la etapa específica tiene prioridad sobre la
       genérica. Si no hay fecha de nacimiento no se calcula etapa.
    """
    assignment = db.scalar(
        select(AnimalStageAssignment)
        .where(
            AnimalStageAssignment.animal_id == animal.id,
            AnimalStageAssignment.started_on <= on_date,
            or_(
                AnimalStageAssignment.ended_on.is_(None),
                AnimalStageAssignment.ended_on > on_date,
            ),
        )
        .order_by(AnimalStageAssignment.started_on.desc())
        .limit(1)
    )
    if assignment is not None:
        stage = db.get(FeedingStage, assignment.stage_id)
        if stage is not None:
            return stage, "assignment"

    if animal.birth_date is None or on_date < animal.birth_date:
        return None, "none"

    age_days = (on_date - animal.birth_date).days
    program = get_active_program(db)
    if program is None:
        return None, "none"

    matches = [
        stage
        for stage in program.stages
        if stage.is_active
        and stage.start_age_day <= age_days < stage.end_age_day
        and (
            stage.production_purpose is None
            or stage.production_purpose == animal.production_purpose
        )
    ]
    if not matches:
        return None, "none"

    specific = [stage for stage in matches if stage.production_purpose == animal.production_purpose]
    stage = specific[0] if specific else matches[0]
    return stage, "age"


# ---------------------------------------------------------------------------
# Registros de alimentación
# ---------------------------------------------------------------------------


def _load_animals(db: Session, animal_ids: list[uuid.UUID]) -> dict[uuid.UUID, Animal]:
    unique_ids = list(dict.fromkeys(animal_ids))
    rows = db.scalars(select(Animal).where(Animal.id.in_(unique_ids))).all()
    found = {animal.id: animal for animal in rows}
    missing = [str(animal_id) for animal_id in unique_ids if animal_id not in found]
    if missing:
        raise AppError(
            "animal_not_found",
            "Uno o más animales no existen.",
            status_code=404,
            details=[
                {"field": "animals", "message": f"Animales no encontrados: {', '.join(missing)}."}
            ],
        )
    inactive = [animal.code for animal in found.values() if animal.status != "active"]
    if inactive:
        raise AppError(
            "animal_not_active",
            "Solo se puede registrar alimentación de animales activos.",
            status_code=422,
            details=[
                {"field": "animals", "message": f"Animales no activos: {', '.join(inactive)}."}
            ],
        )
    return found


def _split_equal(total: Decimal, count: int) -> list[Decimal]:
    """Reparto igualitario cuyo residuo de redondeo va al primer animal.

    Garantiza que la suma de las partes coincida exactamente con el total.
    """
    base = (total / count).quantize(Q4)
    shares = [base] * count
    residue = total - base * count
    if residue != 0:
        shares[0] = _quantize(shares[0] + residue)
    return shares


def _insert_record(
    db: Session,
    payload: FeedingRecordCreate,
    user_id: uuid.UUID,
    corrects_record_id: uuid.UUID | None = None,
) -> FeedingRecord:
    if payload.feeding_date > _today():
        raise AppError(
            "feeding_date_future",
            "No se puede registrar alimentación con fecha futura.",
            status_code=422,
            details=[{"field": "feeding_date", "message": "La fecha no puede ser futura."}],
        )

    product = db.get(FeedProduct, payload.feed_product_id)
    if product is None or not product.is_active:
        raise AppError(
            "feed_product_not_found",
            "Concentrado no encontrado o inactivo.",
            status_code=404,
        )

    animals = _load_animals(db, [item.animal_id for item in payload.animals])
    ordered = [animals[item.animal_id] for item in payload.animals]

    if payload.record_mode == "group":
        delivered = _quantize(payload.quantity_delivered_kg)  # type: ignore[arg-type]
        leftover = _quantize(payload.leftover_kg)  # type: ignore[arg-type]
        if leftover > delivered:
            raise AppError(
                "leftover_exceeds_delivered",
                "El sobrante no puede ser mayor que la cantidad entregada.",
                status_code=422,
            )
        delivered_shares = _split_equal(delivered, len(ordered))
        leftover_shares = _split_equal(leftover, len(ordered))
        inputs = list(zip(ordered, delivered_shares, leftover_shares, strict=True))
        allocation_method = "equal"
    else:
        delivered = ZERO
        leftover = ZERO
        inputs = []
        for animal, item in zip(ordered, payload.animals, strict=True):
            item_delivered = _quantize(item.delivered_kg)
            item_leftover = _quantize(item.leftover_kg)
            if item_leftover > item_delivered:
                raise AppError(
                    "leftover_exceeds_delivered",
                    f"El sobrante de {animal.code} no puede superar lo entregado.",
                    status_code=422,
                )
            delivered += item_delivered
            leftover += item_leftover
            inputs.append((animal, item_delivered, item_leftover))
        allocation_method = "manual"

    consumed = _quantize(delivered - leftover)
    if consumed < 0:
        raise AppError(
            "leftover_exceeds_delivered",
            "El sobrante no puede ser mayor que la cantidad entregada.",
            status_code=422,
        )

    # Costo del concentrado vigente al momento de contabilizar (docs/06 §9)
    # y validación de stock: el consumo descuenta inventario una sola vez.
    stock, unit_cost = inventory_service.get_current_stock_and_cost(
        db, feed_product_id=payload.feed_product_id
    )
    if stock < consumed:
        raise AppError(
            "insufficient_feed_stock",
            "No hay suficiente concentrado en inventario para este consumo.",
            status_code=422,
            details=[
                {
                    "field": "quantity_consumed_kg",
                    "message": f"Disponible {stock} kg, se requieren {consumed} kg.",
                }
            ],
        )

    record = FeedingRecord(
        feeding_date=payload.feeding_date,
        feed_product_id=payload.feed_product_id,
        production_batch_id=payload.production_batch_id,
        record_mode=payload.record_mode,
        quantity_delivered_kg=delivered,
        leftover_kg=leftover,
        quantity_consumed_kg=consumed,
        unit_cost_per_kg_snapshot=unit_cost,
        status="posted",
        corrects_record_id=corrects_record_id,
        idempotency_key=payload.idempotency_key,
        notes=payload.notes,
        created_by=user_id,
    )
    db.add(record)
    db.flush()

    if consumed > 0:
        inventory_service.register_movement(
            db,
            movement_date=payload.feeding_date,
            item_type="feed_product",
            feed_product_id=payload.feed_product_id,
            quantity_kg=-consumed,
            unit_cost_per_kg=unit_cost,
            movement_type="feeding_out",
            reference_type="feeding_record",
            reference_id=record.id,
            notes="Consumo de alimentación",
            idempotency_key=f"feeding:{record.id}:consume",
            user_id=user_id,
        )

    # Costo por animal: share × costo unitario, con residuo de redondeo
    # determinista (al animal de mayor consumo) para que la suma coincida
    # exactamente con el costo total del registro.
    consumed_shares = [
        _quantize(item_delivered - item_leftover) for _, item_delivered, item_leftover in inputs
    ]
    animal_costs = [_quantize(share * unit_cost) for share in consumed_shares]
    residue = _quantize(consumed * unit_cost) - sum(animal_costs, ZERO)
    if residue != 0 and animal_costs:
        largest = max(
            range(len(consumed_shares)), key=lambda index: (consumed_shares[index], -index)
        )
        animal_costs[largest] = _quantize(animal_costs[largest] + residue)

    for index, (animal, animal_delivered, animal_leftover) in enumerate(inputs):
        stage, _source = resolve_stage(db, animal, payload.feeding_date)
        db.add(
            FeedingRecordAnimal(
                feeding_record_id=record.id,
                animal_id=animal.id,
                delivered_share_kg=animal_delivered,
                leftover_share_kg=animal_leftover,
                consumed_share_kg=consumed_shares[index],
                cost_snapshot=animal_costs[index],
                allocation_method=allocation_method,
                stage_id_snapshot=stage.id if stage else None,
                recipe_version_id_snapshot=None,
            )
        )
    db.flush()
    return record


def _find_by_key(db: Session, idempotency_key: str) -> FeedingRecord | None:
    return db.scalar(
        select(FeedingRecord)
        .options(
            selectinload(FeedingRecord.animal_allocations).selectinload(FeedingRecordAnimal.animal),
            selectinload(FeedingRecord.animal_allocations).selectinload(FeedingRecordAnimal.stage),
            selectinload(FeedingRecord.feed_product),
        )
        .where(FeedingRecord.idempotency_key == idempotency_key)
        .execution_options(populate_existing=True)
    )


def _record_query_options():
    return (
        selectinload(FeedingRecord.animal_allocations).selectinload(FeedingRecordAnimal.animal),
        selectinload(FeedingRecord.animal_allocations).selectinload(FeedingRecordAnimal.stage),
        selectinload(FeedingRecord.feed_product),
    )


def serialize_record(record: FeedingRecord) -> dict:
    allocations = sorted(
        record.animal_allocations,
        key=lambda item: item.animal.code if item.animal else str(item.animal_id),
    )
    return {
        "id": record.id,
        "feeding_date": record.feeding_date,
        "feed_product_id": record.feed_product_id,
        "feed_product_name": record.feed_product.name if record.feed_product else None,
        "production_batch_id": record.production_batch_id,
        "record_mode": record.record_mode,
        "quantity_delivered_kg": record.quantity_delivered_kg,
        "leftover_kg": record.leftover_kg,
        "quantity_consumed_kg": record.quantity_consumed_kg,
        "unit_cost_per_kg_snapshot": record.unit_cost_per_kg_snapshot,
        "status": record.status,
        "voided_at": record.voided_at,
        "voided_by": record.voided_by,
        "void_reason": record.void_reason,
        "corrects_record_id": record.corrects_record_id,
        "idempotency_key": record.idempotency_key,
        "notes": record.notes,
        "created_by": record.created_by,
        "created_at": record.created_at,
        "updated_at": record.updated_at,
        "animals": [
            {
                "animal_id": allocation.animal_id,
                "animal_code": allocation.animal.code if allocation.animal else "",
                "delivered_share_kg": allocation.delivered_share_kg,
                "leftover_share_kg": allocation.leftover_share_kg,
                "consumed_share_kg": allocation.consumed_share_kg,
                "cost_snapshot": allocation.cost_snapshot,
                "allocation_method": allocation.allocation_method,
                "stage_id": allocation.stage_id_snapshot,
                "stage_name": allocation.stage.name if allocation.stage else None,
                "recipe_version_id_snapshot": allocation.recipe_version_id_snapshot,
            }
            for allocation in allocations
        ],
    }


def get_record(db: Session, record_id: uuid.UUID) -> dict:
    record = db.scalar(
        select(FeedingRecord)
        .options(*_record_query_options())
        .where(FeedingRecord.id == record_id)
        .execution_options(populate_existing=True)
    )
    if record is None:
        raise AppError("feeding_record_not_found", "Registro de alimentación no encontrado.", 404)
    return serialize_record(record)


def create_record(db: Session, payload: FeedingRecordCreate, user_id: uuid.UUID) -> dict:
    if payload.idempotency_key:
        existing = _find_by_key(db, payload.idempotency_key)
        if existing:
            return serialize_record(existing)

    try:
        record = _insert_record(db, payload, user_id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if payload.idempotency_key:
            existing = _find_by_key(db, payload.idempotency_key)
            if existing:
                return serialize_record(existing)
        raise AppError(
            "feeding_record_conflict",
            "No fue posible registrar la alimentación.",
            status_code=409,
        ) from exc
    return get_record(db, record.id)


def void_record(db: Session, record_id: uuid.UUID, reason: str, user_id: uuid.UUID) -> dict:
    record = db.scalar(
        select(FeedingRecord)
        .options(*_record_query_options())
        .where(FeedingRecord.id == record_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if record is None:
        raise AppError("feeding_record_not_found", "Registro de alimentación no encontrado.", 404)
    if record.status != "posted":
        raise AppError(
            "feeding_record_not_posted",
            "Solo se pueden anular registros vigentes.",
            status_code=409,
        )
    record.status = "voided"
    record.voided_at = _now()
    record.voided_by = user_id
    record.void_reason = reason
    # Reversa auditable: devuelve el concentrado al inventario sin borrar nada.
    if record.quantity_consumed_kg > 0:
        inventory_service.register_movement(
            db,
            movement_date=record.feeding_date,
            item_type="feed_product",
            feed_product_id=record.feed_product_id,
            quantity_kg=record.quantity_consumed_kg,
            unit_cost_per_kg=record.unit_cost_per_kg_snapshot or ZERO,
            movement_type="reversal",
            reference_type="feeding_record",
            reference_id=record.id,
            notes=f"Anulación de registro de alimentación: {reason}",
            idempotency_key=f"feeding:{record.id}:void",
            user_id=user_id,
        )
    db.commit()
    return get_record(db, record.id)


def correct_record(
    db: Session,
    record_id: uuid.UUID,
    payload: FeedingRecordCreate,
    reason: str,
    user_id: uuid.UUID,
) -> dict:
    if payload.idempotency_key:
        existing = _find_by_key(db, payload.idempotency_key)
        if existing and existing.corrects_record_id == record_id:
            return serialize_record(existing)

    original = db.scalar(
        select(FeedingRecord).where(FeedingRecord.id == record_id).with_for_update()
    )
    if original is None:
        raise AppError("feeding_record_not_found", "Registro de alimentación no encontrado.", 404)
    if original.status != "posted":
        raise AppError(
            "feeding_record_not_posted",
            "Solo se pueden corregir registros vigentes.",
            status_code=409,
        )

    # Se revierte primero el inventario del original (devolución auditable)
    # para que el reemplazo valide stock con la cantidad ya restituida.
    original.status = "voided"
    original.voided_at = _now()
    original.voided_by = user_id
    original.void_reason = f"Corrección: {reason}"
    if original.quantity_consumed_kg > 0:
        inventory_service.register_movement(
            db,
            movement_date=original.feeding_date,
            item_type="feed_product",
            feed_product_id=original.feed_product_id,
            quantity_kg=original.quantity_consumed_kg,
            unit_cost_per_kg=original.unit_cost_per_kg_snapshot or ZERO,
            movement_type="reversal",
            reference_type="feeding_record",
            reference_id=original.id,
            notes=f"Corrección de registro de alimentación: {reason}",
            idempotency_key=f"feeding:{original.id}:void",
            user_id=user_id,
        )
    db.flush()

    try:
        replacement = _insert_record(db, payload, user_id, corrects_record_id=original.id)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            "feeding_record_conflict",
            "No fue posible corregir el registro.",
            status_code=409,
        ) from exc
    return get_record(db, replacement.id)


def list_records(
    db: Session,
    *,
    animal_id: uuid.UUID | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
    conds = []
    if from_date:
        conds.append(FeedingRecord.feeding_date >= from_date)
    if to_date:
        conds.append(FeedingRecord.feeding_date <= to_date)
    if status:
        conds.append(FeedingRecord.status == status)

    stmt = select(FeedingRecord)
    if animal_id:
        stmt = stmt.join(FeedingRecordAnimal).where(FeedingRecordAnimal.animal_id == animal_id)
    if conds:
        stmt = stmt.where(*conds)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = (
        db.scalars(
            stmt.options(*_record_query_options())
            .order_by(FeedingRecord.feeding_date.desc(), FeedingRecord.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .all()
    )
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [serialize_record(record) for record in rows],
        "from_date": from_date,
        "to_date": to_date,
    }


def summary(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
) -> dict:
    """Consumo real acumulado solo con registros vigentes (posted)."""
    conds = [FeedingRecord.status == "posted"]
    if from_date:
        conds.append(FeedingRecord.feeding_date >= from_date)
    if to_date:
        conds.append(FeedingRecord.feeding_date <= to_date)
    if animal_id:
        conds.append(FeedingRecordAnimal.animal_id == animal_id)
    if stage_id:
        conds.append(FeedingRecordAnimal.stage_id_snapshot == stage_id)

    by_animal_rows = db.execute(
        select(
            FeedingRecordAnimal.animal_id,
            Animal.code,
            func.coalesce(func.sum(FeedingRecordAnimal.consumed_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
        )
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .join(Animal, FeedingRecordAnimal.animal_id == Animal.id)
        .where(*conds)
        .group_by(FeedingRecordAnimal.animal_id, Animal.code)
        .order_by(Animal.code)
    ).all()

    by_stage_rows = db.execute(
        select(
            FeedingRecordAnimal.stage_id_snapshot,
            FeedingStage.name,
            func.coalesce(func.sum(FeedingRecordAnimal.consumed_share_kg), ZERO),
            func.coalesce(func.sum(FeedingRecordAnimal.cost_snapshot), ZERO),
        )
        .join(FeedingRecord, FeedingRecordAnimal.feeding_record_id == FeedingRecord.id)
        .join(FeedingStage, FeedingRecordAnimal.stage_id_snapshot == FeedingStage.id, isouter=True)
        .where(*conds)
        .group_by(FeedingRecordAnimal.stage_id_snapshot, FeedingStage.name)
        .order_by(FeedingStage.name.asc().nulls_last())
    ).all()

    by_animal = [
        {
            "animal_id": row[0],
            "animal_code": row[1],
            "consumed_kg": _quantize(row[2]),
            "cost_hnl": _quantize(row[3]),
        }
        for row in by_animal_rows
    ]
    by_stage = [
        {
            "stage_id": row[0],
            "stage_name": row[1],
            "consumed_kg": _quantize(row[2]),
            "cost_hnl": _quantize(row[3]),
        }
        for row in by_stage_rows
    ]
    group_total = _quantize(sum((item["consumed_kg"] for item in by_animal), ZERO))
    group_total_cost = _quantize(sum((item["cost_hnl"] for item in by_animal), ZERO))

    return {
        "from_date": from_date,
        "to_date": to_date,
        "group_total_kg": group_total,
        "group_total_cost_hnl": group_total_cost,
        "by_animal": by_animal,
        "by_stage": by_stage,
    }


def suggestions(db: Session, on_date: date, animal_ids: list[uuid.UUID] | None = None) -> dict:
    """Etapa y ración planificada por animal para una fecha (solo lectura).

    Los valores son planificados/estimados; nunca se convierten en consumo
    real (docs/06 §3–§4).
    """
    stmt = select(Animal).where(Animal.status == "active").order_by(Animal.code)
    if animal_ids:
        stmt = stmt.where(Animal.id.in_(animal_ids))
    animals = db.scalars(stmt).all()

    items = []
    for animal in animals:
        stage, source = resolve_stage(db, animal, on_date)
        age_days = (on_date - animal.birth_date).days if animal.birth_date else None
        items.append(
            {
                "animal_id": animal.id,
                "animal_code": animal.code,
                "age_days": age_days if age_days is not None and age_days >= 0 else None,
                "birth_date_is_estimated": animal.birth_date_is_estimated,
                "stage_id": stage.id if stage else None,
                "stage_name": stage.name if stage else None,
                "planned_ration_kg_per_animal": (
                    stage.daily_ration_kg_per_animal if stage else None
                ),
                "stage_source": source,
            }
        )
    return {"date": on_date, "animals": items}

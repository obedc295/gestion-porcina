from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.models.animal import Animal
from app.models.audit import AuditLog
from app.models.expense import Expense, ExpenseAllocation, ExpenseCategory
from app.schemas.expense import (
    ExpenseCategoryCreate,
    ExpenseCategoryUpdate,
    ExpenseCreate,
    ExpenseUpdate,
)

ZERO = Decimal("0")
Q4 = Decimal("0.0001")
MAX_PAGE_SIZE = 100


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Q4)


def _now() -> datetime:
    return datetime.now(ZoneInfo(get_settings().app_timezone))


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


# ---------------------------------------------------------------------------
# Categorías
# ---------------------------------------------------------------------------


def _category_to_dict(category: ExpenseCategory, expense_count: int = 0) -> dict:
    return {
        "id": category.id,
        "name": category.name,
        "cost_behavior": category.cost_behavior,
        "is_active": category.is_active,
        "expense_count": expense_count,
    }


def _load_category(
    db: Session, category_id: uuid.UUID, *, require_active: bool = True
) -> ExpenseCategory:
    category = db.get(ExpenseCategory, category_id)
    if category is None:
        raise AppError("expense_category_not_found", "Categoría de gasto no encontrada.", 404)
    if require_active and not category.is_active:
        raise AppError(
            "expense_category_inactive",
            "La categoría de gasto está inactiva.",
            status_code=422,
            details=[{"field": "category_id", "message": "Selecciona una categoría activa."}],
        )
    return category


def list_categories(db: Session, *, include_inactive: bool = True) -> list[dict]:
    stmt = select(ExpenseCategory)
    if not include_inactive:
        stmt = stmt.where(ExpenseCategory.is_active.is_(True))
    categories = db.scalars(stmt.order_by(ExpenseCategory.name)).all()

    counts = dict(
        db.execute(
            select(Expense.category_id, func.count())
            .where(Expense.status == "posted")
            .group_by(Expense.category_id)
        ).all()
    )
    return [_category_to_dict(category, counts.get(category.id, 0)) for category in categories]


def create_category(db: Session, payload: ExpenseCategoryCreate) -> dict:
    category = ExpenseCategory(name=payload.name, cost_behavior=payload.cost_behavior)
    db.add(category)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            "expense_category_conflict",
            "No fue posible crear la categoría de gasto.",
            status_code=409,
        ) from exc
    return _category_to_dict(category)


def update_category(db: Session, category_id: uuid.UUID, payload: ExpenseCategoryUpdate) -> dict:
    category = _load_category(db, category_id, require_active=False)
    data = payload.model_dump(exclude_unset=True)

    # Cambiar el comportamiento de costo reinterpreta gastos históricos:
    # solo se permite si la categoría aún no tiene gastos registrados.
    if "cost_behavior" in data and data["cost_behavior"] != category.cost_behavior:
        used = db.scalar(
            select(func.count()).select_from(Expense).where(Expense.category_id == category.id)
        )
        if used:
            raise AppError(
                "expense_category_in_use",
                (
                    "No se puede cambiar el comportamiento de costo: "
                    "la categoría ya tiene gastos registrados."
                ),
                status_code=409,
            )

    for field, value in data.items():
        setattr(category, field, value)
    db.commit()
    expense_count = db.scalar(
        select(func.count())
        .select_from(Expense)
        .where(Expense.category_id == category.id, Expense.status == "posted")
    )
    return _category_to_dict(category, expense_count or 0)


# ---------------------------------------------------------------------------
# Gastos
# ---------------------------------------------------------------------------


def _expense_snapshot(expense: Expense) -> dict[str, Any]:
    """Snapshot JSON-serializable para auditoría (sin Decimal ni date crudos)."""
    return {
        "expense_date": _iso(expense.expense_date),
        "category_id": str(expense.category_id),
        "description": expense.description,
        "amount": str(expense.amount),
        "animal_id": str(expense.animal_id) if expense.animal_id else None,
        "allocation_method": expense.allocation_method,
        "reference": expense.reference,
        "status": expense.status,
        "allocation_total": str(
            _quantize(sum((a.allocated_amount for a in expense.allocations), ZERO))
        ),
    }


def _add_audit(
    db: Session,
    *,
    user_id: uuid.UUID,
    action: str,
    expense_id: uuid.UUID,
    before_data: dict | None,
    after_data: dict | None,
    ip_address: str | None,
) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type="expense",
            entity_id=expense_id,
            before_data=before_data,
            after_data=after_data,
            ip_address=ip_address,
        )
    )


def _validate_animal_binding(
    db: Session, category: ExpenseCategory, animal_id: uuid.UUID | None
) -> Animal | None:
    """Gasto directo exige animal; los demás comportamientos no lo admiten (docs/06 §10)."""
    if category.cost_behavior == "direct_animal":
        if animal_id is None:
            raise AppError(
                "expense_animal_required",
                "Un gasto directo debe estar asignado a un cerdo.",
                status_code=422,
                details=[{"field": "animal_id", "message": "Selecciona el cerdo relacionado."}],
            )
        animal = db.get(Animal, animal_id)
        if animal is None:
            raise AppError("animal_not_found", "Cerdo no encontrado.", status_code=404)
        return animal

    if animal_id is not None:
        raise AppError(
            "expense_animal_not_allowed",
            (
                "Esta categoría no admite asignación directa a un cerdo; "
                "registra un gasto de categoría direct_animal."
            ),
            status_code=422,
            details=[{"field": "animal_id", "message": "Categoría no compatible con un cerdo."}],
        )
    return None


def _split_equal(total: Decimal, count: int) -> list[Decimal]:
    """Reparto igualitario cuyo residuo de redondeo va al primer animal.

    Misma lógica que el reparto de alimentación (feeding._split_equal):
    la suma de las partes coincide exactamente con el total.
    """
    base = (total / count).quantize(Q4)
    shares = [base] * count
    residue = total - base * count
    if residue != 0:
        shares[0] = _quantize(shares[0] + residue)
    return shares


def _eligible_animals_for_shared(db: Session, expense_date: date) -> list[Animal]:
    """Cerdo activos elegibles para repartir un gasto compartido.

    Se ordenan por `code` para que el residuo de redondeo sea determinista.
    """
    return list(
        db.scalars(
            select(Animal)
            .where(
                Animal.status == "active",
                or_(Animal.entry_date.is_(None), Animal.entry_date <= expense_date),
            )
            .order_by(Animal.code.asc())
        ).all()
    )


def _sync_allocations(
    db: Session,
    expense: Expense,
    *,
    category: ExpenseCategory | None = None,
    animal_ids: list[uuid.UUID] | None = None,
) -> None:
    """Reconstruye `expense_allocations` según el comportamiento del gasto.

    - direct_animal: sin filas de reparto (ya va en `expenses.animal_id`).
    - shared_farm: reparto igualitario entre cerdo elegibles; si ya existía
      una base (al editar monto), se reutiliza el mismo conjunto de animales.
    - inventory_related / production_overhead: sin reparto (evita doble
      conteo con inventario/fabricación; docs/06 §10).
    """
    if category is None:
        category = expense.category
    previous = list(expense.allocations)
    if animal_ids is None and previous:
        snapshot = previous[0].allocation_basis_snapshot or {}
        raw_ids = snapshot.get("animal_ids")
        if isinstance(raw_ids, list) and raw_ids:
            animal_ids = [uuid.UUID(str(item)) for item in raw_ids]

    for allocation in previous:
        db.delete(allocation)
    db.flush()

    if category.cost_behavior == "direct_animal":
        expense.allocation_method = "direct"
        return
    if category.cost_behavior != "shared_farm":
        expense.allocation_method = None
        return

    expense.allocation_method = "equal_animals"
    if expense.amount <= ZERO:
        return

    if animal_ids is None:
        animals = _eligible_animals_for_shared(db, expense.expense_date)
        animal_ids = [animal.id for animal in animals]
    if not animal_ids:
        return

    shares = _split_equal(expense.amount, len(animal_ids))
    basis = {
        "method": "equal_animals",
        "split": "equal_residue_first_by_code",
        "expense_date": expense.expense_date.isoformat(),
        "animal_ids": [str(item) for item in animal_ids],
        "total_amount": str(_quantize(expense.amount)),
    }
    for animal_id, share in zip(animal_ids, shares, strict=True):
        db.add(
            ExpenseAllocation(
                expense_id=expense.id,
                animal_id=animal_id,
                allocated_amount=share,
                allocation_basis_snapshot=basis,
            )
        )
    db.flush()


def _expense_query_options():
    return (
        selectinload(Expense.category),
        selectinload(Expense.animal),
        selectinload(Expense.allocations).selectinload(ExpenseAllocation.animal),
    )


def serialize_expense(expense: Expense) -> dict:
    category = expense.category
    animal = expense.animal
    return {
        "id": expense.id,
        "expense_date": expense.expense_date,
        "category_id": expense.category_id,
        "category_name": category.name if category else "",
        "cost_behavior": category.cost_behavior if category else "shared_farm",
        "description": expense.description,
        "amount": expense.amount,
        "animal_id": expense.animal_id,
        "animal_code": animal.code if animal else None,
        "allocation_method": expense.allocation_method,
        "status": expense.status,
        "voided_at": expense.voided_at,
        "voided_by": expense.voided_by,
        "void_reason": expense.void_reason,
        "reference": expense.reference,
        "idempotency_key": expense.idempotency_key,
        "created_by": expense.created_by,
        "created_at": expense.created_at,
        "updated_at": expense.updated_at,
        "allocations": [
            {
                "animal_id": allocation.animal_id,
                "animal_code": allocation.animal.code if allocation.animal else None,
                "allocated_amount": allocation.allocated_amount,
                "allocation_basis_snapshot": allocation.allocation_basis_snapshot,
            }
            for allocation in sorted(
                expense.allocations,
                key=lambda item: item.animal.code if item.animal else "",
            )
        ],
    }


def _load_expense(db: Session, expense_id: uuid.UUID, *, for_update: bool = False) -> Expense:
    stmt = (
        select(Expense)
        .options(*_expense_query_options())
        .where(Expense.id == expense_id)
        .execution_options(populate_existing=True)
    )
    if for_update:
        stmt = stmt.with_for_update()
    expense = db.scalar(stmt)
    if expense is None:
        raise AppError("expense_not_found", "Gasto no encontrado.", 404)
    return expense


def _find_by_key(db: Session, idempotency_key: str) -> Expense | None:
    return db.scalar(
        select(Expense)
        .options(*_expense_query_options())
        .where(Expense.idempotency_key == idempotency_key)
        .execution_options(populate_existing=True)
    )


def get_expense(db: Session, expense_id: uuid.UUID) -> dict:
    return serialize_expense(_load_expense(db, expense_id))


def create_expense(
    db: Session,
    payload: ExpenseCreate,
    *,
    user_id: uuid.UUID,
    ip_address: str | None = None,
) -> dict:
    if payload.idempotency_key:
        existing = _find_by_key(db, payload.idempotency_key)
        if existing:
            return serialize_expense(existing)

    category = _load_category(db, payload.category_id)
    _validate_animal_binding(db, category, payload.animal_id)

    expense = Expense(
        expense_date=payload.expense_date,
        category_id=category.id,
        description=payload.description,
        amount=_quantize(payload.amount),
        animal_id=payload.animal_id,
        allocation_method="direct" if category.cost_behavior == "direct_animal" else None,
        status="posted",
        reference=payload.reference,
        idempotency_key=payload.idempotency_key,
        created_by=user_id,
    )
    db.add(expense)
    try:
        db.flush()
        _sync_allocations(db, expense)
        _add_audit(
            db,
            user_id=user_id,
            action="expense.created",
            expense_id=expense.id,
            before_data=None,
            after_data=_expense_snapshot(expense),
            ip_address=ip_address,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if payload.idempotency_key:
            existing = _find_by_key(db, payload.idempotency_key)
            if existing:
                return serialize_expense(existing)
        raise AppError(
            "expense_conflict",
            "No fue posible registrar el gasto.",
            status_code=409,
        ) from exc
    return get_expense(db, expense.id)


def update_expense(
    db: Session,
    expense_id: uuid.UUID,
    payload: ExpenseUpdate,
    *,
    user_id: uuid.UUID,
    ip_address: str | None = None,
) -> dict:
    expense = _load_expense(db, expense_id, for_update=True)
    if expense.status != "posted":
        raise AppError(
            "expense_not_posted",
            "Solo se pueden editar gastos vigentes; anula y registra uno nuevo.",
            status_code=409,
        )

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return serialize_expense(expense)

    before_data = _expense_snapshot(expense)

    category = expense.category
    if "category_id" in changes:
        category = _load_category(db, changes["category_id"])
        # Al salir de direct_animal se limpia el vínculo con el cerdo.
        if category.cost_behavior != "direct_animal":
            changes["animal_id"] = None

    animal_id = changes.get("animal_id", expense.animal_id)
    # Solo valida el vínculo si cambia la categoría o el animal.
    if "category_id" in changes or "animal_id" in changes:
        _validate_animal_binding(db, category, animal_id)

    if "amount" in changes and changes["amount"] is not None:
        changes["amount"] = _quantize(changes["amount"])

    for field, value in changes.items():
        setattr(expense, field, value)

    if "category_id" in changes:
        expense.allocation_method = "direct" if category.cost_behavior == "direct_animal" else None

    # Reconstruir reparto cuando cambian monto, categoría o fecha (D-008).
    if {"amount", "category_id", "expense_date"} & set(changes):
        _sync_allocations(db, expense, category=category)

    try:
        db.flush()
        after_data = _expense_snapshot(expense)
        if after_data != before_data:
            _add_audit(
                db,
                user_id=user_id,
                action="expense.updated",
                expense_id=expense.id,
                before_data=before_data,
                after_data=after_data,
                ip_address=ip_address,
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            "expense_conflict",
            "No fue posible actualizar el gasto.",
            status_code=409,
        ) from exc
    return get_expense(db, expense.id)


def void_expense(
    db: Session,
    expense_id: uuid.UUID,
    reason: str,
    *,
    user_id: uuid.UUID,
    ip_address: str | None = None,
) -> dict:
    expense = _load_expense(db, expense_id, for_update=True)
    if expense.status != "posted":
        raise AppError(
            "expense_not_posted",
            "Solo se pueden anular gastos vigentes.",
            status_code=409,
        )

    before_data = _expense_snapshot(expense)
    expense.status = "voided"
    expense.voided_at = _now()
    expense.voided_by = user_id
    expense.void_reason = reason
    db.flush()
    after_data = _expense_snapshot(expense)
    after_data["void_reason"] = reason
    _add_audit(
        db,
        user_id=user_id,
        action="expense.voided",
        expense_id=expense.id,
        before_data=before_data,
        after_data=after_data,
        ip_address=ip_address,
    )
    db.commit()
    return get_expense(db, expense.id)


def list_expenses(
    db: Session,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    category_id: uuid.UUID | None = None,
    animal_id: uuid.UUID | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
    conds = []
    if from_date:
        conds.append(Expense.expense_date >= from_date)
    if to_date:
        conds.append(Expense.expense_date <= to_date)
    if category_id:
        conds.append(Expense.category_id == category_id)
    if animal_id:
        conds.append(Expense.animal_id == animal_id)
    if status:
        conds.append(Expense.status == status)

    stmt = select(Expense)
    if conds:
        stmt = stmt.where(*conds)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.options(*_expense_query_options())
        .order_by(Expense.expense_date.desc(), Expense.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [serialize_expense(expense) for expense in rows],
        "from_date": from_date,
        "to_date": to_date,
    }


def expense_history(db: Session, expense_id: uuid.UUID) -> list[dict]:
    """Entradas de auditoría del gasto (trazabilidad de ediciones y anulaciones)."""
    _load_expense(db, expense_id)
    rows = db.execute(
        select(AuditLog)
        .where(AuditLog.entity_type == "expense", AuditLog.entity_id == expense_id)
        .order_by(AuditLog.created_at.desc())
    ).scalars()
    return [
        {
            "id": audit.id,
            "action": audit.action,
            "user_id": audit.user_id,
            "before_data": audit.before_data,
            "after_data": audit.after_data,
            "created_at": audit.created_at,
        }
        for audit in rows
    ]

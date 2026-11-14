from __future__ import annotations

import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.models import Animal, AuditLog, User
from app.schemas.animal import (
    AnimalCreate,
    AnimalHistoryEntry,
    AnimalResponse,
    AnimalStatusUpdate,
    AnimalUpdate,
    SortOrder,
)

MAX_PAGE_SIZE = 100


def _today() -> date:
    return datetime.now(ZoneInfo(get_settings().app_timezone)).date()


def _age_days(birth_date: date | None) -> int | None:
    if birth_date is None:
        return None
    return max(0, (_today() - birth_date).days)


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _animal_snapshot(animal: Animal) -> dict[str, object]:
    return {
        "code": animal.code,
        "name": animal.name,
        "sex": animal.sex,
        "birth_date": _iso(animal.birth_date),
        "birth_date_is_estimated": animal.birth_date_is_estimated,
        "origin": animal.origin,
        "production_purpose": animal.production_purpose,
        "status": animal.status,
        "entry_date": _iso(animal.entry_date),
        "exit_date": _iso(animal.exit_date),
        "notes": animal.notes,
    }


def serialize_animal(animal: Animal) -> AnimalResponse:
    return AnimalResponse(
        id=animal.id,
        code=animal.code,
        name=animal.name,
        sex=animal.sex,
        birth_date=animal.birth_date,
        birth_date_is_estimated=animal.birth_date_is_estimated,
        age_days=_age_days(animal.birth_date),
        origin=animal.origin,
        production_purpose=animal.production_purpose,
        status=animal.status,
        entry_date=animal.entry_date,
        exit_date=animal.exit_date,
        notes=animal.notes,
        created_at=animal.created_at,
        updated_at=animal.updated_at,
    )


def _get_animal_or_404(db: Session, animal_id: uuid.UUID) -> Animal:
    animal = db.get(Animal, animal_id)
    if animal is None:
        raise AppError("animal_not_found", "Cerdo no encontrado.", status_code=404)
    return animal


def _ensure_code_available(db: Session, code: str, exclude_id: uuid.UUID | None = None) -> None:
    statement = select(Animal.id).where(func.lower(Animal.code) == code.lower())
    if exclude_id is not None:
        statement = statement.where(Animal.id != exclude_id)
    if db.scalar(statement) is not None:
        raise AppError(
            "animal_code_taken",
            "Ya existe un cerdo con ese identificador.",
            status_code=409,
            details=[
                {
                    "field": "code",
                    "message": "El identificador debe ser único.",
                }
            ],
        )


def _validate_dates(
    *,
    birth_date: date | None,
    birth_date_is_estimated: bool,
    entry_date: date | None,
    exit_date: date | None,
) -> None:
    today = _today()
    if birth_date is not None and birth_date > today:
        raise AppError(
            "invalid_birth_date",
            "La fecha de nacimiento no puede ser futura.",
            status_code=422,
            details=[{"field": "birth_date", "message": "No puede ser una fecha futura."}],
        )
    if birth_date_is_estimated and birth_date is None:
        raise AppError(
            "missing_birth_date",
            "Indica la fecha de nacimiento estimada.",
            status_code=422,
            details=[
                {
                    "field": "birth_date",
                    "message": "La fecha es obligatoria cuando se marca como estimada.",
                }
            ],
        )
    if entry_date is not None and birth_date is not None and entry_date < birth_date:
        raise AppError(
            "invalid_entry_date",
            "La fecha de alta no puede ser anterior al nacimiento.",
            status_code=422,
            details=[
                {"field": "entry_date", "message": "Debe ser igual o posterior al nacimiento."}
            ],
        )
    if exit_date is not None and entry_date is not None and exit_date < entry_date:
        raise AppError(
            "invalid_exit_date",
            "La fecha de baja no puede ser anterior a la fecha de alta.",
            status_code=422,
            details=[
                {"field": "exit_date", "message": "Debe ser igual o posterior a la fecha de alta."}
            ],
        )
    if exit_date is not None and birth_date is not None and exit_date < birth_date:
        raise AppError(
            "invalid_exit_date",
            "La fecha de baja no puede ser anterior al nacimiento.",
            status_code=422,
            details=[
                {"field": "exit_date", "message": "Debe ser igual o posterior al nacimiento."}
            ],
        )


def _add_audit(
    db: Session,
    *,
    user_id: uuid.UUID,
    action: str,
    animal_id: uuid.UUID,
    before_data: dict[str, object] | None,
    after_data: dict[str, object] | None,
    ip_address: str | None,
) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type="animal",
            entity_id=animal_id,
            before_data=before_data,
            after_data=after_data,
            ip_address=ip_address,
        )
    )


def list_animals(
    db: Session,
    *,
    q: str | None,
    status: str | None,
    production_purpose: str | None,
    page: int,
    page_size: int,
    sort_by: str,
    sort_order: SortOrder,
) -> tuple[list[Animal], int]:
    filters = []
    if q and q.strip():
        term = f"%{q.strip().lower()}%"
        filters.append(
            or_(
                func.lower(Animal.code).like(term),
                func.lower(func.coalesce(Animal.name, "")).like(term),
            )
        )
    if status:
        filters.append(Animal.status == status)
    if production_purpose:
        filters.append(Animal.production_purpose == production_purpose)

    count_statement = select(func.count()).select_from(Animal)
    if filters:
        count_statement = count_statement.where(*filters)
    total = db.scalar(count_statement) or 0

    sort_columns = {
        "code": Animal.code,
        "name": Animal.name,
        "birth_date": Animal.birth_date,
        "status": Animal.status,
        "created_at": Animal.created_at,
        "updated_at": Animal.updated_at,
    }
    sort_column = sort_columns.get(sort_by, Animal.code)
    ordering = sort_column.asc() if sort_order == "asc" else sort_column.desc()

    statement = select(Animal)
    if filters:
        statement = statement.where(*filters)
    statement = (
        statement.order_by(ordering, Animal.code.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(db.scalars(statement).all()), total


def create_animal(
    db: Session,
    payload: AnimalCreate,
    *,
    user_id: uuid.UUID,
    ip_address: str | None,
) -> Animal:
    _ensure_code_available(db, payload.code)
    _validate_dates(
        birth_date=payload.birth_date,
        birth_date_is_estimated=payload.birth_date_is_estimated,
        entry_date=payload.entry_date,
        exit_date=payload.exit_date,
    )

    animal = Animal(
        code=payload.code,
        name=payload.name,
        sex=payload.sex,
        birth_date=payload.birth_date,
        birth_date_is_estimated=payload.birth_date_is_estimated,
        origin=payload.origin,
        production_purpose=payload.production_purpose,
        status=payload.status,
        entry_date=payload.entry_date,
        exit_date=payload.exit_date,
        notes=payload.notes,
    )
    db.add(animal)
    try:
        db.flush()
        _add_audit(
            db,
            user_id=user_id,
            action="animal.created",
            animal_id=animal.id,
            before_data=None,
            after_data=_animal_snapshot(animal),
            ip_address=ip_address,
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            "animal_code_taken",
            "Ya existe un cerdo con ese identificador.",
            status_code=409,
        ) from exc
    db.refresh(animal)
    return animal


def get_animal(db: Session, animal_id: uuid.UUID) -> Animal:
    return _get_animal_or_404(db, animal_id)


def update_animal(
    db: Session,
    animal_id: uuid.UUID,
    payload: AnimalUpdate,
    *,
    user_id: uuid.UUID,
    ip_address: str | None,
) -> Animal:
    animal = _get_animal_or_404(db, animal_id)
    before_data = _animal_snapshot(animal)
    changes = payload.model_dump(exclude_unset=True)

    required_fields = {"code", "production_purpose", "status"}
    for field in required_fields & changes.keys():
        if changes[field] is None:
            raise AppError(
                "invalid_animal_data",
                "Hay campos obligatorios vacíos.",
                status_code=422,
                details=[{"field": field, "message": "Este campo es obligatorio."}],
            )

    if "code" in changes:
        _ensure_code_available(db, str(changes["code"]), exclude_id=animal.id)

    final_birth_date = changes.get("birth_date", animal.birth_date)
    final_birth_estimated = changes.get("birth_date_is_estimated", animal.birth_date_is_estimated)
    final_entry_date = changes.get("entry_date", animal.entry_date)
    final_exit_date = changes.get("exit_date", animal.exit_date)
    _validate_dates(
        birth_date=final_birth_date,
        birth_date_is_estimated=bool(final_birth_estimated),
        entry_date=final_entry_date,
        exit_date=final_exit_date,
    )

    for field, value in changes.items():
        setattr(animal, field, value)

    try:
        db.flush()
        after_data = _animal_snapshot(animal)
        if after_data != before_data:
            _add_audit(
                db,
                user_id=user_id,
                action="animal.updated",
                animal_id=animal.id,
                before_data=before_data,
                after_data=after_data,
                ip_address=ip_address,
            )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            "animal_code_taken",
            "Ya existe un cerdo con ese identificador.",
            status_code=409,
        ) from exc
    db.refresh(animal)
    return animal


def change_status(
    db: Session,
    animal_id: uuid.UUID,
    payload: AnimalStatusUpdate,
    *,
    user_id: uuid.UUID,
    ip_address: str | None,
) -> Animal:
    animal = _get_animal_or_404(db, animal_id)
    before_data = _animal_snapshot(animal)
    animal.status = payload.status
    db.flush()
    _add_audit(
        db,
        user_id=user_id,
        action="animal.status_changed",
        animal_id=animal.id,
        before_data=before_data,
        after_data=_animal_snapshot(animal),
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(animal)
    return animal


def get_animal_history(db: Session, animal_id: uuid.UUID) -> list[AnimalHistoryEntry]:
    _get_animal_or_404(db, animal_id)
    rows = db.execute(
        select(AuditLog, User.username)
        .outerjoin(User, AuditLog.user_id == User.id)
        .where(AuditLog.entity_type == "animal", AuditLog.entity_id == animal_id)
        .order_by(AuditLog.created_at.desc())
    ).all()
    return [
        AnimalHistoryEntry(
            id=audit.id,
            action=audit.action,
            before_data=audit.before_data,
            after_data=audit.after_data,
            created_at=audit.created_at,
            username=username,
        )
        for audit, username in rows
    ]

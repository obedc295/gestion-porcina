from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.models.ingredient import Ingredient
from app.models.recipe import Recipe, RecipeVersion, RecipeVersionLine
from app.schemas.recipe import RecipeCreate, RecipeLineCreate, RecipeUpdate, RecipeVersionCreate
from app.services import inventory as inventory_service

WEIGHT_TOLERANCE = Decimal("0.0001")
ZERO = Decimal("0")
Q4 = Decimal("0.0001")


def _quantize(value: Decimal) -> Decimal:
    """Cuantiza a la precisión de almacenamiento NUMERIC(14,4)."""
    return value.quantize(Q4)


def _version_to_dict(db: Session, version: RecipeVersion, target_batch_weight_kg: Decimal) -> dict:
    lines_total = sum((line.quantity_kg for line in version.lines), ZERO)
    difference = lines_total - target_batch_weight_kg
    return {
        "id": version.id,
        "recipe_id": version.recipe_id,
        "version_number": version.version_number,
        "valid_from": version.valid_from,
        "valid_to": version.valid_to,
        "status": version.status,
        "notes": version.notes,
        "created_by": version.created_by,
        "lines": [
            {
                "ingredient_id": line.ingredient_id,
                "ingredient_name": line.ingredient.name if line.ingredient else None,
                "quantity_kg": line.quantity_kg,
                "sort_order": line.sort_order,
                "notes": line.notes,
            }
            for line in sorted(version.lines, key=lambda item: item.sort_order)
        ],
        "lines_total_kg": lines_total,
        "weight_difference_kg": difference,
        "weight_warning": abs(difference) > WEIGHT_TOLERANCE,
        "created_at": version.created_at,
    }


def _recipe_to_dict(db: Session, recipe: Recipe) -> dict:
    active = next((v for v in recipe.versions if v.status == "active"), None)
    latest_number = max((v.version_number for v in recipe.versions), default=0)
    active_dict = None
    lines_total = ZERO
    difference = ZERO
    warning = False
    if active:
        active_dict = _version_to_dict(db, active, recipe.target_batch_weight_kg)
        lines_total = active_dict["lines_total_kg"]
        difference = active_dict["weight_difference_kg"]
        warning = active_dict["weight_warning"]
    else:
        difference = -recipe.target_batch_weight_kg
        warning = True
    return {
        "id": recipe.id,
        "name": recipe.name,
        "stage_id": recipe.stage_id,
        "description": recipe.description,
        "batch_basis_kg": recipe.batch_basis_kg,
        "target_batch_weight_kg": recipe.target_batch_weight_kg,
        "is_active": recipe.is_active,
        "created_at": recipe.created_at,
        "updated_at": recipe.updated_at,
        "active_version": active_dict,
        "latest_version_number": latest_number,
        "lines_total_kg": lines_total,
        "weight_difference_kg": difference,
        "weight_warning": warning,
    }


def _load_recipe(db: Session, recipe_id: uuid.UUID) -> Recipe:
    recipe = db.scalar(
        select(Recipe)
        .options(selectinload(Recipe.versions).selectinload(RecipeVersion.lines))
        .where(Recipe.id == recipe_id)
        .execution_options(populate_existing=True)
    )
    if not recipe:
        raise AppError("recipe_not_found", "Receta no encontrada.", status_code=404)
    return recipe


def _validate_lines(db: Session, lines: Sequence[RecipeLineCreate]) -> dict[uuid.UUID, Ingredient]:
    seen: set[uuid.UUID] = set()
    for line in lines:
        if line.ingredient_id in seen:
            raise AppError(
                "duplicate_recipe_ingredient",
                "La receta no puede repetir el mismo ingrediente.",
                status_code=422,
                details=[{"field": "lines", "message": str(line.ingredient_id)}],
            )
        seen.add(line.ingredient_id)

    ingredient_ids = list(seen)
    rows = db.scalars(
        select(Ingredient).where(Ingredient.id.in_(ingredient_ids)).with_for_update()
    ).all()
    found = {row.id: row for row in rows}
    missing = seen - set(found)
    if missing:
        raise AppError(
            "ingredient_not_found",
            "Uno o más ingredientes no existen.",
            status_code=404,
            details=[{"field": "lines", "message": f"Ingrediente no encontrado: {missing.pop()}"}],
        )
    inactive = [row.name for row in found.values() if not row.is_active]
    if inactive:
        raise AppError(
            "ingredient_inactive",
            "La receta no puede usar ingredientes inactivos.",
            status_code=422,
            details=[{"field": "lines", "message": ", ".join(inactive)}],
        )
    return found


def list_recipes(db: Session) -> list[dict]:
    recipes = db.scalars(
        select(Recipe)
        .options(selectinload(Recipe.versions).selectinload(RecipeVersion.lines))
        .order_by(Recipe.name)
    ).all()
    return [_recipe_to_dict(db, recipe) for recipe in recipes]


def get_recipe(db: Session, recipe_id: uuid.UUID) -> dict:
    return _recipe_to_dict(db, _load_recipe(db, recipe_id))


def update_recipe(db: Session, recipe_id: uuid.UUID, payload: RecipeUpdate) -> dict:
    recipe = _load_recipe(db, recipe_id)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(recipe, field, value)
    db.commit()
    return get_recipe(db, recipe.id)


def create_recipe(db: Session, payload: RecipeCreate, user_id: uuid.UUID) -> dict:
    _validate_lines(db, payload.initial_lines)

    recipe = Recipe(
        name=payload.name,
        stage_id=payload.stage_id,
        description=payload.description,
        batch_basis_kg=payload.batch_basis_kg,
        target_batch_weight_kg=payload.target_batch_weight_kg,
        is_active=payload.is_active,
    )
    db.add(recipe)
    db.flush()

    version = RecipeVersion(
        recipe_id=recipe.id,
        version_number=1,
        valid_from=date.today(),
        status="active",
        created_by=user_id,
    )
    db.add(version)
    db.flush()

    for index, line_p in enumerate(payload.initial_lines):
        db.add(
            RecipeVersionLine(
                recipe_version_id=version.id,
                ingredient_id=line_p.ingredient_id,
                quantity_kg=_quantize(line_p.quantity_kg),
                sort_order=index,
                notes=line_p.notes,
            )
        )

    db.commit()
    return get_recipe(db, recipe.id)


def list_versions(db: Session, recipe_id: uuid.UUID) -> list[dict]:
    recipe = _load_recipe(db, recipe_id)
    ordered = sorted(recipe.versions, key=lambda item: item.version_number, reverse=True)
    return [_version_to_dict(db, version, recipe.target_batch_weight_kg) for version in ordered]


def get_version(db: Session, recipe_id: uuid.UUID, version_id: uuid.UUID) -> dict:
    recipe = _load_recipe(db, recipe_id)
    version = next((v for v in recipe.versions if v.id == version_id), None)
    if not version:
        raise AppError("recipe_version_not_found", "Versión no encontrada.", status_code=404)
    return _version_to_dict(db, version, recipe.target_batch_weight_kg)


def create_recipe_version(
    db: Session, recipe_id: uuid.UUID, payload: RecipeVersionCreate, user_id: uuid.UUID
) -> dict:
    recipe = _load_recipe(db, recipe_id)
    _validate_lines(db, payload.lines)

    active = next((v for v in recipe.versions if v.status == "active"), None)
    if active and payload.valid_from < active.valid_from:
        raise AppError(
            "invalid_valid_from",
            "La nueva versión no puede iniciar antes que la versión activa.",
            status_code=422,
            details=[
                {
                    "field": "valid_from",
                    "message": f"Versión activa desde {active.valid_from.isoformat()}.",
                }
            ],
        )

    last_number = max((v.version_number for v in recipe.versions), default=0)

    if payload.activate:
        db.execute(
            update(RecipeVersion)
            .where(RecipeVersion.recipe_id == recipe_id, RecipeVersion.status == "active")
            .values(status="archived", valid_to=payload.valid_from)
        )

    version = RecipeVersion(
        recipe_id=recipe_id,
        version_number=last_number + 1,
        valid_from=payload.valid_from,
        status="active" if payload.activate else "draft",
        notes=payload.notes,
        created_by=user_id,
    )
    db.add(version)
    db.flush()

    for index, line_p in enumerate(payload.lines):
        db.add(
            RecipeVersionLine(
                recipe_version_id=version.id,
                ingredient_id=line_p.ingredient_id,
                quantity_kg=_quantize(line_p.quantity_kg),
                sort_order=index,
                notes=line_p.notes,
            )
        )

    db.commit()
    return get_version(db, recipe_id, version.id)


def cost_estimate(db: Session, recipe_id: uuid.UUID, version_id: uuid.UUID) -> dict:
    version_dict = get_version(db, recipe_id, version_id)
    recipe = _load_recipe(db, recipe_id)

    lines = []
    total = ZERO
    computed: list[tuple[dict, Decimal, Decimal]] = []
    for line in version_dict["lines"]:
        _, unit_cost = inventory_service.get_current_stock_and_cost(
            db, ingredient_id=line["ingredient_id"]
        )
        line_cost = (line["quantity_kg"] * unit_cost).quantize(Decimal("0.0001"))
        computed.append((line, unit_cost, line_cost))
        total += line_cost

    for line, unit_cost, line_cost in computed:
        share = ZERO
        if total > 0:
            share = (line_cost / total * 100).quantize(Decimal("0.01"))
        lines.append(
            {
                "ingredient_id": line["ingredient_id"],
                "ingredient_name": line["ingredient_name"] or "Ingrediente",
                "quantity_kg": line["quantity_kg"],
                "unit_cost_per_kg": unit_cost,
                "line_cost": line_cost,
                "share_percent": share,
            }
        )

    return {
        "recipe_id": recipe.id,
        "recipe_name": recipe.name,
        "version_id": version_dict["id"],
        "version_number": version_dict["version_number"],
        "target_batch_weight_kg": recipe.target_batch_weight_kg,
        "lines_total_kg": version_dict["lines_total_kg"],
        "lines": lines,
        "ingredient_cost_total": total.quantize(Decimal("0.0001")),
        "computed_at": datetime.now(UTC),
    }

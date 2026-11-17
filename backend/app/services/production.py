from __future__ import annotations

import uuid
from datetime import datetime
from decimal import ROUND_FLOOR, Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.models.ingredient import Ingredient
from app.models.production import FeedProduct, ProductionBatch, ProductionBatchLine
from app.models.recipe import Recipe, RecipeVersion, RecipeVersionLine
from app.schemas.production import FeedProductCreate, ProductionBatchCreate
from app.services import inventory as inventory_service

# Conversión exacta acordada: saco de 100 lb (docs/06 §1).
BAG_SIZE_KG = Decimal("45.359237")
ZERO = Decimal("0")
Q4 = Decimal("0.0001")


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Q4)


# --- Feed products ---


def list_feed_products(db: Session) -> list[FeedProduct]:
    return db.scalars(
        select(FeedProduct).where(FeedProduct.is_active.is_(True)).order_by(FeedProduct.name)
    ).all()


def create_feed_product(db: Session, payload: FeedProductCreate) -> FeedProduct:
    product = FeedProduct(**payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


# --- Batches ---


def _lock_ingredients(db: Session, ingredient_ids: set[uuid.UUID]) -> dict[uuid.UUID, Ingredient]:
    if not ingredient_ids:
        return {}
    rows = db.scalars(
        select(Ingredient)
        .where(Ingredient.id.in_(ingredient_ids))
        .order_by(Ingredient.id)
        .with_for_update()
    ).all()
    return {row.id: row for row in rows}


def _load_batch(db: Session, batch_id: uuid.UUID) -> ProductionBatch:
    batch = db.scalar(
        select(ProductionBatch)
        .options(
            selectinload(ProductionBatch.lines).selectinload(ProductionBatchLine.ingredient),
            selectinload(ProductionBatch.feed_product),
            selectinload(ProductionBatch.recipe_version).selectinload(RecipeVersion.recipe),
        )
        .where(ProductionBatch.id == batch_id)
        .execution_options(populate_existing=True)
    )
    if not batch:
        raise AppError("batch_not_found", "Lote de fabricación no encontrado.", status_code=404)
    return batch


def _batch_to_dict(batch: ProductionBatch) -> dict:
    lines = []
    for line in sorted(batch.lines, key=lambda item: item.ingredient_name_snapshot):
        share = ZERO
        if batch.total_cost > 0:
            share = (line.line_cost / batch.total_cost * 100).quantize(Decimal("0.01"))
        lines.append(
            {
                "id": line.id,
                "ingredient_id": line.ingredient_id,
                "ingredient_name_snapshot": line.ingredient_name_snapshot,
                "quantity_kg": line.quantity_kg,
                "unit_cost_per_kg_snapshot": line.unit_cost_per_kg_snapshot,
                "line_cost": line.line_cost,
                "share_percent": share,
            }
        )
    version = batch.recipe_version
    return {
        "id": batch.id,
        "batch_code": batch.batch_code,
        "produced_at": batch.produced_at,
        "feed_product_id": batch.feed_product_id,
        "feed_product_name": batch.feed_product.name if batch.feed_product else None,
        "recipe_version_id": batch.recipe_version_id,
        "recipe_id": version.recipe_id if version else None,
        "recipe_name": version.recipe.name if version and version.recipe else None,
        "version_number": version.version_number if version else None,
        "target_quantity_kg": batch.target_quantity_kg,
        "actual_quantity_kg": batch.actual_quantity_kg,
        "bag_size_kg": batch.bag_size_kg,
        "bag_count": batch.bag_count,
        "ingredient_cost_total": batch.ingredient_cost_total,
        "manufacturing_overhead_total": batch.manufacturing_overhead_total,
        "total_cost": batch.total_cost,
        "cost_per_kg": batch.cost_per_kg,
        "cost_per_100lb_bag": batch.cost_per_100lb_bag,
        "status": batch.status,
        "notes": batch.notes,
        "idempotency_key": batch.idempotency_key,
        "created_by": batch.created_by,
        "lines": lines,
        "created_at": batch.created_at,
    }


def list_batches(db: Session) -> list[dict]:
    batches = db.scalars(
        select(ProductionBatch)
        .options(
            selectinload(ProductionBatch.lines).selectinload(ProductionBatchLine.ingredient),
            selectinload(ProductionBatch.feed_product),
            selectinload(ProductionBatch.recipe_version).selectinload(RecipeVersion.recipe),
        )
        .order_by(ProductionBatch.produced_at.desc(), ProductionBatch.created_at.desc())
    ).all()
    return [_batch_to_dict(batch) for batch in batches]


def get_batch(db: Session, batch_id: uuid.UUID) -> dict:
    return _batch_to_dict(_load_batch(db, batch_id))


def _find_batch_by_key(db: Session, idempotency_key: str) -> ProductionBatch | None:
    return db.scalar(
        select(ProductionBatch)
        .options(
            selectinload(ProductionBatch.lines).selectinload(ProductionBatchLine.ingredient),
            selectinload(ProductionBatch.feed_product),
            selectinload(ProductionBatch.recipe_version).selectinload(RecipeVersion.recipe),
        )
        .where(ProductionBatch.idempotency_key == idempotency_key)
    )


def create_batch(db: Session, payload: ProductionBatchCreate, user_id: uuid.UUID) -> dict:
    if payload.idempotency_key:
        existing = _find_batch_by_key(db, payload.idempotency_key)
        if existing:
            return _batch_to_dict(existing)

    version = db.scalar(
        select(RecipeVersion)
        .options(
            selectinload(RecipeVersion.lines).selectinload(RecipeVersionLine.ingredient),
            selectinload(RecipeVersion.recipe),
        )
        .where(RecipeVersion.id == payload.recipe_version_id)
        .with_for_update()
    )
    if not version or not version.recipe:
        raise AppError(
            "recipe_version_not_found",
            "Versión de receta no encontrada.",
            status_code=404,
        )

    product = db.get(FeedProduct, payload.feed_product_id)
    if not product or not product.is_active:
        raise AppError(
            "feed_product_not_found",
            "Producto de concentrado no encontrado o inactivo.",
            status_code=404,
        )

    recipe: Recipe = version.recipe
    target_quantity = payload.target_quantity_kg or recipe.target_batch_weight_kg
    scale = target_quantity / recipe.target_batch_weight_kg
    if scale <= 0:
        raise AppError(
            "invalid_target_quantity",
            "El peso objetivo del lote debe ser mayor que cero.",
            status_code=422,
        )

    # Cantidad utilizada de cada ingrediente: líneas de la receta escaladas al
    # peso objetivo del lote (supuesto D-014).
    planned: list[tuple[RecipeVersionLine, Decimal]] = []
    for line in version.lines:
        quantity_used = _quantize(line.quantity_kg * scale)
        if quantity_used <= 0:
            raise AppError(
                "invalid_recipe_quantity",
                "La receta contiene cantidades que no pueden escalarse.",
                status_code=422,
            )
        planned.append((line, quantity_used))

    ingredient_ids = {line.ingredient_id for line, _ in planned}
    ingredients = _lock_ingredients(db, ingredient_ids)

    costs: dict[uuid.UUID, tuple[Decimal, Decimal]] = {}
    shortages = []
    for line, quantity_used in planned:
        ingredient = ingredients.get(line.ingredient_id)
        if ingredient is None:
            raise AppError(
                "ingredient_not_found",
                "Ingrediente de la receta no encontrado.",
                status_code=404,
            )
        stock, unit_cost = inventory_service.get_current_stock_and_cost(
            db, ingredient_id=ingredient.id
        )
        costs[ingredient.id] = (stock, unit_cost)
        if stock < quantity_used:
            shortages.append(
                {
                    "field": "lines",
                    "message": (
                        f"{ingredient.name}: disponible {stock} kg, "
                        f"se requieren {quantity_used} kg."
                    ),
                }
            )

    if shortages:
        raise AppError(
            "insufficient_stock",
            "Inventario insuficiente de ingredientes para fabricar el lote.",
            status_code=422,
            details=shortages,
        )

    ingredient_cost_total = ZERO
    costed_lines: list[tuple[RecipeVersionLine, Decimal, Decimal, Decimal]] = []
    for line, quantity_used in planned:
        unit_cost = costs[line.ingredient_id][1]
        line_cost = _quantize(quantity_used * unit_cost)
        ingredient_cost_total += line_cost
        costed_lines.append((line, quantity_used, unit_cost, line_cost))

    overhead = payload.manufacturing_overhead_total
    total_cost = ingredient_cost_total + overhead
    if payload.actual_quantity_kg <= 0:
        raise AppError(
            "invalid_actual_quantity",
            "La cantidad real producida debe ser mayor que cero.",
            status_code=422,
        )

    cost_per_kg = _quantize(total_cost / payload.actual_quantity_kg)
    # Costo por saco de 100 lb: costo/kg × 45.359237 (docs/06 §8).
    cost_per_100lb_bag = _quantize((total_cost / payload.actual_quantity_kg) * BAG_SIZE_KG)

    bag_count = payload.bag_count
    if bag_count is None:
        bag_count = int((payload.actual_quantity_kg / BAG_SIZE_KG).to_integral_value(ROUND_FLOOR))

    batch = ProductionBatch(
        batch_code=_next_batch_code(payload.produced_at),
        produced_at=payload.produced_at,
        feed_product_id=product.id,
        recipe_version_id=version.id,
        target_quantity_kg=_quantize(target_quantity),
        actual_quantity_kg=payload.actual_quantity_kg,
        bag_size_kg=BAG_SIZE_KG,
        bag_count=bag_count,
        ingredient_cost_total=ingredient_cost_total,
        manufacturing_overhead_total=overhead,
        total_cost=total_cost,
        cost_per_kg=cost_per_kg,
        cost_per_100lb_bag=cost_per_100lb_bag,
        status="posted",
        notes=payload.notes,
        idempotency_key=payload.idempotency_key,
        created_by=user_id,
    )
    db.add(batch)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if payload.idempotency_key:
            existing = _find_batch_by_key(db, payload.idempotency_key)
            if existing:
                return _batch_to_dict(existing)
        raise AppError(
            "batch_conflict",
            "No fue posible registrar el lote de fabricación.",
            status_code=409,
        ) from exc

    for line, quantity_used, unit_cost, line_cost in costed_lines:
        ingredient = ingredients[line.ingredient_id]
        movement = inventory_service.register_movement(
            db,
            movement_date=payload.produced_at.date(),
            item_type="ingredient",
            ingredient_id=ingredient.id,
            quantity_kg=-quantity_used,
            unit_cost_per_kg=unit_cost,
            movement_type="production_out",
            reference_type="production_batch",
            reference_id=batch.id,
            notes=f"Fabricación lote {batch.batch_code}",
            idempotency_key=f"batch:{batch.id}:consume:{ingredient.id}",
            user_id=user_id,
        )
        db.flush()
        db.add(
            ProductionBatchLine(
                production_batch_id=batch.id,
                ingredient_id=ingredient.id,
                ingredient_name_snapshot=ingredient.name,
                quantity_kg=quantity_used,
                unit_cost_per_kg_snapshot=unit_cost,
                line_cost=line_cost,
                inventory_movement_id=movement.id,
            )
        )

    inventory_service.register_movement(
        db,
        movement_date=payload.produced_at.date(),
        item_type="feed_product",
        feed_product_id=product.id,
        quantity_kg=payload.actual_quantity_kg,
        unit_cost_per_kg=cost_per_kg,
        movement_type="production_in",
        reference_type="production_batch",
        reference_id=batch.id,
        notes=f"Fabricación lote {batch.batch_code}",
        idempotency_key=f"batch:{batch.id}:produce",
        user_id=user_id,
    )

    db.commit()
    return get_batch(db, batch.id)


def _next_batch_code(produced_at: datetime) -> str:
    return f"L-{produced_at.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"


def void_batch(db: Session, batch_id: uuid.UUID, user_id: uuid.UUID) -> dict:
    batch = _load_batch(db, batch_id)
    if batch.status != "posted":
        raise AppError(
            "batch_not_posted",
            "Solo se pueden anular lotes registrados.",
            status_code=409,
        )

    stock, _ = inventory_service.get_current_stock_and_cost(
        db, feed_product_id=batch.feed_product_id
    )
    if stock < batch.actual_quantity_kg:
        raise AppError(
            "insufficient_stock_for_void",
            "No se puede anular el lote: el inventario de concentrado no alcanza para revertirlo.",
            status_code=422,
            details=[
                {
                    "field": "feed_product",
                    "message": (
                        f"Disponible {stock} kg, se requieren {batch.actual_quantity_kg} kg."
                    ),
                }
            ],
        )

    for line in batch.lines:
        inventory_service.register_movement(
            db,
            movement_date=batch.produced_at.date(),
            item_type="ingredient",
            ingredient_id=line.ingredient_id,
            quantity_kg=line.quantity_kg,
            unit_cost_per_kg=line.unit_cost_per_kg_snapshot,
            movement_type="reversal",
            reference_type="production_batch",
            reference_id=batch.id,
            notes=f"Anulación de lote {batch.batch_code}",
            idempotency_key=f"batch:{batch.id}:void:consume:{line.ingredient_id}",
            user_id=user_id,
        )

    inventory_service.register_movement(
        db,
        movement_date=batch.produced_at.date(),
        item_type="feed_product",
        feed_product_id=batch.feed_product_id,
        quantity_kg=-batch.actual_quantity_kg,
        unit_cost_per_kg=batch.cost_per_kg,
        movement_type="reversal",
        reference_type="production_batch",
        reference_id=batch.id,
        notes=f"Anulación de lote {batch.batch_code}",
        idempotency_key=f"batch:{batch.id}:void:produce",
        user_id=user_id,
    )

    batch.status = "voided"
    db.commit()
    return get_batch(db, batch.id)

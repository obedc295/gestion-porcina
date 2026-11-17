from __future__ import annotations

import uuid
from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import AppError
from app.models.ingredient import Ingredient, IngredientPurchase, IngredientPurchaseLine, Supplier
from app.schemas.ingredient import (
    IngredientCreate,
    IngredientUpdate,
    PurchaseCreate,
    SupplierCreate,
    SupplierUpdate,
)
from app.services import inventory as inventory_service

LB_TO_KG = Decimal("0.45359237")
Q4 = Decimal("0.0001")


def _quantize(value: Decimal) -> Decimal:
    """Cuantiza a la precisión de almacenamiento NUMERIC(14,4)."""
    return value.quantize(Q4)


# --- Suppliers ---


def list_suppliers(db: Session) -> Sequence[Supplier]:
    return db.scalars(
        select(Supplier).where(Supplier.is_active.is_(True)).order_by(Supplier.name)
    ).all()


def create_supplier(db: Session, payload: SupplierCreate) -> Supplier:
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


def update_supplier(db: Session, supplier_id: uuid.UUID, payload: SupplierUpdate) -> Supplier:
    supplier = db.get(Supplier, supplier_id)
    if not supplier:
        raise AppError("supplier_not_found", "Proveedor no encontrado.", status_code=404)

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)

    db.commit()
    db.refresh(supplier)
    return supplier


# --- Ingredients ---


def _ingredient_with_stock(db: Session, ing: Ingredient) -> dict:
    stock, cost = inventory_service.get_current_stock_and_cost(db, ingredient_id=ing.id)
    return {
        "id": ing.id,
        "name": ing.name,
        "category": ing.category,
        "base_unit": ing.base_unit,
        "reorder_level_kg": ing.reorder_level_kg,
        "is_active": ing.is_active,
        "notes": ing.notes,
        "created_at": ing.created_at,
        "updated_at": ing.updated_at,
        "current_stock_kg": stock,
        "unit_cost_hnl": cost,
    }


def list_ingredients(db: Session) -> list[dict]:
    ingredients = db.scalars(select(Ingredient).order_by(Ingredient.name)).all()
    return [_ingredient_with_stock(db, ing) for ing in ingredients]


def get_ingredient(db: Session, ingredient_id: uuid.UUID) -> dict:
    ing = db.get(Ingredient, ingredient_id)
    if not ing:
        raise AppError("ingredient_not_found", "Ingrediente no encontrado.", status_code=404)
    return _ingredient_with_stock(db, ing)


def create_ingredient(db: Session, payload: IngredientCreate) -> Ingredient:
    existing = db.scalar(select(Ingredient).where(Ingredient.name.ilike(payload.name.strip())))
    if existing:
        raise AppError(
            "ingredient_name_taken",
            "Ya existe un ingrediente con ese nombre.",
            status_code=409,
        )
    ingredient = Ingredient(**payload.model_dump())
    db.add(ingredient)
    db.commit()
    db.refresh(ingredient)
    return ingredient


def update_ingredient(
    db: Session, ingredient_id: uuid.UUID, payload: IngredientUpdate
) -> Ingredient:
    ingredient = db.get(Ingredient, ingredient_id)
    if not ingredient:
        raise AppError("ingredient_not_found", "Ingrediente no encontrado.", status_code=404)

    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"]:
        existing = db.scalar(
            select(Ingredient).where(
                Ingredient.name.ilike(data["name"].strip()),
                Ingredient.id != ingredient_id,
            )
        )
        if existing:
            raise AppError(
                "ingredient_name_taken",
                "Ya existe un ingrediente con ese nombre.",
                status_code=409,
            )

    for field, value in data.items():
        setattr(ingredient, field, value)

    db.commit()
    db.refresh(ingredient)
    return ingredient


# --- Purchases ---


def _lock_ingredients(db: Session, ingredient_ids: set[uuid.UUID]) -> dict[uuid.UUID, Ingredient]:
    if not ingredient_ids:
        return {}
    rows = db.scalars(
        select(Ingredient)
        .where(Ingredient.id.in_(ingredient_ids))
        .order_by(Ingredient.id)
        .with_for_update()
    ).all()
    found = {row.id: row for row in rows}
    missing = ingredient_ids - set(found)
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
            "No se puede comprar un ingrediente inactivo.",
            status_code=422,
            details=[{"field": "lines", "message": ", ".join(inactive)}],
        )
    return found


def _purchase_to_dict(purchase: IngredientPurchase) -> dict:
    lines = []
    for line in purchase.lines:
        lines.append(
            {
                "id": line.id,
                "ingredient_id": line.ingredient_id,
                "ingredient_name": line.ingredient.name if line.ingredient else None,
                "quantity_original": line.quantity_original,
                "unit_original": line.unit_original,
                "quantity_kg": line.quantity_kg,
                "unit_price_original": line.unit_price_original,
                "line_total": line.line_total,
                "landed_cost_per_kg": line.landed_cost_per_kg,
            }
        )
    return {
        "id": purchase.id,
        "purchase_date": purchase.purchase_date,
        "supplier_id": purchase.supplier_id,
        "supplier_name": purchase.supplier.name if purchase.supplier else None,
        "reference": purchase.reference,
        "status": purchase.status,
        "subtotal": purchase.subtotal,
        "additional_cost": purchase.additional_cost,
        "total_cost": purchase.total_cost,
        "notes": purchase.notes,
        "idempotency_key": purchase.idempotency_key,
        "created_by": purchase.created_by,
        "lines": lines,
        "created_at": purchase.created_at,
    }


def _find_purchase_by_key(db: Session, idempotency_key: str) -> IngredientPurchase | None:
    return db.scalar(
        select(IngredientPurchase)
        .options(
            selectinload(IngredientPurchase.lines).selectinload(IngredientPurchaseLine.ingredient),
            selectinload(IngredientPurchase.supplier),
        )
        .where(IngredientPurchase.idempotency_key == idempotency_key)
    )


def _load_purchase(db: Session, purchase_id: uuid.UUID) -> IngredientPurchase:
    purchase = db.scalar(
        select(IngredientPurchase)
        .options(
            selectinload(IngredientPurchase.lines).selectinload(IngredientPurchaseLine.ingredient),
            selectinload(IngredientPurchase.supplier),
        )
        .where(IngredientPurchase.id == purchase_id)
        .execution_options(populate_existing=True)
    )
    if not purchase:
        raise AppError("purchase_not_found", "Compra no encontrada.", status_code=404)
    return purchase


def create_purchase(db: Session, payload: PurchaseCreate, user_id: uuid.UUID) -> dict:
    if payload.idempotency_key:
        existing = _find_purchase_by_key(db, payload.idempotency_key)
        if existing:
            return _purchase_to_dict(existing)

    ingredient_ids = {line.ingredient_id for line in payload.lines}
    _lock_ingredients(db, ingredient_ids)

    if payload.supplier_id:
        supplier = db.get(Supplier, payload.supplier_id)
        if not supplier or not supplier.is_active:
            raise AppError(
                "supplier_not_found",
                "Proveedor no encontrado o inactivo.",
                status_code=404,
            )

    subtotal = Decimal("0")
    line_data = []

    for line in payload.lines:
        quantity_original = line.quantity_original
        if quantity_original <= 0:
            raise AppError(
                "invalid_quantity",
                "La cantidad comprada debe ser mayor que cero.",
                status_code=422,
                details=[{"field": "lines", "message": "Cantidad debe ser mayor que cero."}],
            )
        qty_kg = quantity_original
        if line.unit_original == "lb":
            qty_kg = _quantize(quantity_original * LB_TO_KG)

        line_total = _quantize(quantity_original * line.unit_price_original)
        subtotal += line_total
        line_data.append({"line": line, "qty_kg": qty_kg, "line_total": line_total})

    total_cost = _quantize(subtotal + payload.additional_cost)

    purchase = IngredientPurchase(
        purchase_date=payload.purchase_date,
        supplier_id=payload.supplier_id,
        reference=payload.reference,
        subtotal=subtotal,
        additional_cost=payload.additional_cost,
        total_cost=total_cost,
        notes=payload.notes,
        idempotency_key=payload.idempotency_key,
        created_by=user_id,
        status="posted",
    )
    db.add(purchase)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if payload.idempotency_key:
            existing = _find_purchase_by_key(db, payload.idempotency_key)
            if existing:
                return _purchase_to_dict(existing)
        raise AppError(
            "purchase_conflict",
            "No fue posible registrar la compra.",
            status_code=409,
        ) from exc

    for index, data in enumerate(line_data):
        line_p = data["line"]
        line_total = data["line_total"]

        # D-005 (propuesta): costos adicionales distribuidos proporcionalmente al valor
        # de cada línea.
        landed_cost_share = Decimal("0")
        if subtotal > 0:
            landed_cost_share = (line_total / subtotal) * payload.additional_cost

        landed_total = line_total + landed_cost_share
        landed_cost_per_kg = _quantize(landed_total / data["qty_kg"])

        purchase_line = IngredientPurchaseLine(
            purchase_id=purchase.id,
            ingredient_id=line_p.ingredient_id,
            quantity_original=line_p.quantity_original,
            unit_original=line_p.unit_original,
            quantity_kg=data["qty_kg"],
            unit_price_original=line_p.unit_price_original,
            line_total=line_total,
            landed_cost_per_kg=landed_cost_per_kg,
        )
        db.add(purchase_line)

        inventory_service.register_movement(
            db,
            movement_date=payload.purchase_date,
            item_type="ingredient",
            ingredient_id=line_p.ingredient_id,
            quantity_kg=data["qty_kg"],
            unit_cost_per_kg=landed_cost_per_kg,
            movement_type="purchase_in",
            reference_type="ingredient_purchase",
            reference_id=purchase.id,
            notes=f"Compra {purchase.reference or purchase.id}",
            idempotency_key=f"purchase:{purchase.id}:{index}",
            user_id=user_id,
        )

    db.commit()
    return _purchase_to_dict(_load_purchase(db, purchase.id))


def list_purchases(db: Session) -> list[dict]:
    purchases = db.scalars(
        select(IngredientPurchase)
        .options(
            selectinload(IngredientPurchase.lines).selectinload(IngredientPurchaseLine.ingredient),
            selectinload(IngredientPurchase.supplier),
        )
        .order_by(IngredientPurchase.purchase_date.desc(), IngredientPurchase.created_at.desc())
    ).all()
    return [_purchase_to_dict(purchase) for purchase in purchases]


def get_purchase(db: Session, purchase_id: uuid.UUID) -> dict:
    return _purchase_to_dict(_load_purchase(db, purchase_id))


def void_purchase(db: Session, purchase_id: uuid.UUID, user_id: uuid.UUID) -> dict:
    purchase = _load_purchase(db, purchase_id)
    if purchase.status != "posted":
        raise AppError(
            "purchase_not_posted",
            "Solo se pueden anular compras registradas.",
            status_code=409,
        )

    _lock_ingredients(db, {line.ingredient_id for line in purchase.lines})

    for line in purchase.lines:
        stock, _ = inventory_service.get_current_stock_and_cost(
            db, ingredient_id=line.ingredient_id
        )
        if stock < line.quantity_kg:
            raise AppError(
                "insufficient_stock_for_void",
                "No se puede anular la compra: el inventario actual no alcanza para revertirla.",
                status_code=422,
                details=[
                    {
                        "field": "lines",
                        "message": (
                            f"{line.ingredient.name}: disponible {stock} kg, "
                            f"se requieren {line.quantity_kg} kg."
                        ),
                    }
                ],
            )

    for index, line in enumerate(purchase.lines):
        inventory_service.register_movement(
            db,
            movement_date=purchase.purchase_date,
            item_type="ingredient",
            ingredient_id=line.ingredient_id,
            quantity_kg=-line.quantity_kg,
            unit_cost_per_kg=line.landed_cost_per_kg,
            movement_type="reversal",
            reference_type="ingredient_purchase",
            reference_id=purchase.id,
            notes=f"Anulación de compra {purchase.reference or purchase.id}",
            idempotency_key=f"purchase:{purchase.id}:void:{index}",
            user_id=user_id,
        )

    purchase.status = "voided"
    db.commit()
    return _purchase_to_dict(_load_purchase(db, purchase.id))


def price_history(db: Session, ingredient_id: uuid.UUID) -> list[dict]:
    ing = db.get(Ingredient, ingredient_id)
    if not ing:
        raise AppError("ingredient_not_found", "Ingrediente no encontrado.", status_code=404)

    rows = db.execute(
        select(IngredientPurchaseLine, IngredientPurchase, Supplier)
        .join(
            IngredientPurchase,
            IngredientPurchaseLine.purchase_id == IngredientPurchase.id,
        )
        .outerjoin(Supplier, IngredientPurchase.supplier_id == Supplier.id)
        .where(IngredientPurchaseLine.ingredient_id == ingredient_id)
        .order_by(
            IngredientPurchase.purchase_date.desc(),
            IngredientPurchase.created_at.desc(),
        )
    ).all()

    return [
        {
            "purchase_id": purchase.id,
            "purchase_date": purchase.purchase_date,
            "supplier_name": supplier.name if supplier else None,
            "reference": purchase.reference,
            "quantity_original": line.quantity_original,
            "unit_original": line.unit_original,
            "quantity_kg": line.quantity_kg,
            "unit_price_original": line.unit_price_original,
            "line_total": line.line_total,
            "landed_cost_per_kg": line.landed_cost_per_kg,
            "status": purchase.status,
        }
        for line, purchase, supplier in rows
    ]

from __future__ import annotations

import uuid

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import CurrentUser, DatabaseSession
from app.models.feeding import FeedingStage
from app.schemas.ingredient import (
    IngredientCreate,
    IngredientResponse,
    IngredientUpdate,
    PriceHistoryEntry,
    PurchaseCreate,
    PurchaseResponse,
    SupplierCreate,
    SupplierResponse,
    SupplierUpdate,
)
from app.services import ingredients as ingredient_service

router = APIRouter(prefix="/api/v1/catalog", tags=["catalog"])

# --- Suppliers ---


@router.get("/suppliers", response_model=list[SupplierResponse])
def list_suppliers(db: DatabaseSession, _user: CurrentUser):
    return ingredient_service.list_suppliers(db)


@router.post("/suppliers", response_model=SupplierResponse, status_code=201)
def create_supplier(payload: SupplierCreate, db: DatabaseSession, _user: CurrentUser):
    return ingredient_service.create_supplier(db, payload)


@router.patch("/suppliers/{supplier_id}", response_model=SupplierResponse)
def update_supplier(
    supplier_id: uuid.UUID, payload: SupplierUpdate, db: DatabaseSession, _user: CurrentUser
):
    return ingredient_service.update_supplier(db, supplier_id, payload)


# --- Ingredients ---


@router.get("/ingredients", response_model=list[IngredientResponse])
def list_ingredients(db: DatabaseSession, _user: CurrentUser):
    return ingredient_service.list_ingredients(db)


@router.get("/ingredients/{ingredient_id}", response_model=IngredientResponse)
def get_ingredient(ingredient_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return ingredient_service.get_ingredient(db, ingredient_id)


@router.post("/ingredients", response_model=IngredientResponse, status_code=201)
def create_ingredient(payload: IngredientCreate, db: DatabaseSession, _user: CurrentUser):
    return ingredient_service.create_ingredient(db, payload)


@router.patch("/ingredients/{ingredient_id}", response_model=IngredientResponse)
def update_ingredient(
    ingredient_id: uuid.UUID, payload: IngredientUpdate, db: DatabaseSession, _user: CurrentUser
):
    return ingredient_service.update_ingredient(db, ingredient_id, payload)


@router.get(
    "/ingredients/{ingredient_id}/price-history",
    response_model=list[PriceHistoryEntry],
)
def ingredient_price_history(ingredient_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return ingredient_service.price_history(db, ingredient_id)


# --- Purchases ---


@router.get("/purchases", response_model=list[PurchaseResponse])
def list_purchases(db: DatabaseSession, _user: CurrentUser):
    return ingredient_service.list_purchases(db)


@router.get("/purchases/{purchase_id}", response_model=PurchaseResponse)
def get_purchase(purchase_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return ingredient_service.get_purchase(db, purchase_id)


@router.post("/purchases", response_model=PurchaseResponse, status_code=201)
def create_purchase(payload: PurchaseCreate, db: DatabaseSession, current_user: CurrentUser):
    return ingredient_service.create_purchase(db, payload, current_user.id)


@router.post("/purchases/{purchase_id}/void", response_model=PurchaseResponse)
def void_purchase(purchase_id: uuid.UUID, db: DatabaseSession, current_user: CurrentUser):
    return ingredient_service.void_purchase(db, purchase_id, current_user.id)


# --- Feeding stages (solo lectura, para asociar fórmulas a etapas) ---


@router.get("/stages")
def list_stages(db: DatabaseSession, _user: CurrentUser):
    rows = db.scalars(
        select(FeedingStage)
        .where(FeedingStage.is_active.is_(True))
        .order_by(FeedingStage.sort_order, FeedingStage.name)
    ).all()
    return [
        {
            "id": stage.id,
            "program_id": stage.program_id,
            "name": stage.name,
            "sort_order": stage.sort_order,
            "start_age_day": stage.start_age_day,
            "end_age_day": stage.end_age_day,
            "is_active": stage.is_active,
        }
        for stage in rows
    ]

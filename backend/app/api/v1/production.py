from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUser, DatabaseSession
from app.schemas.production import (
    FeedProductCreate,
    FeedProductResponse,
    ProductionBatchCreate,
    ProductionBatchResponse,
)
from app.services import production as production_service

router = APIRouter(prefix="/api/v1/production", tags=["production"])


@router.get("/feed-products", response_model=list[FeedProductResponse])
def list_feed_products(db: DatabaseSession, _user: CurrentUser):
    return production_service.list_feed_products(db)


@router.post("/feed-products", response_model=FeedProductResponse, status_code=201)
def create_feed_product(payload: FeedProductCreate, db: DatabaseSession, _user: CurrentUser):
    return production_service.create_feed_product(db, payload)


@router.get("/batches", response_model=list[ProductionBatchResponse])
def list_batches(db: DatabaseSession, _user: CurrentUser):
    return production_service.list_batches(db)


@router.get("/batches/{batch_id}", response_model=ProductionBatchResponse)
def get_batch(batch_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return production_service.get_batch(db, batch_id)


@router.post("/batches", response_model=ProductionBatchResponse, status_code=201)
def create_batch(payload: ProductionBatchCreate, db: DatabaseSession, current_user: CurrentUser):
    return production_service.create_batch(db, payload, current_user.id)


@router.post("/batches/{batch_id}/void", response_model=ProductionBatchResponse)
def void_batch(batch_id: uuid.UUID, db: DatabaseSession, current_user: CurrentUser):
    return production_service.void_batch(db, batch_id, current_user.id)

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUser, DatabaseSession
from app.schemas.recipe import (
    RecipeCostEstimate,
    RecipeCreate,
    RecipeResponse,
    RecipeUpdate,
    RecipeVersionCreate,
    RecipeVersionResponse,
)
from app.services import recipes as recipe_service

router = APIRouter(prefix="/api/v1/recipes", tags=["recipes"])


@router.get("", response_model=list[RecipeResponse])
def list_recipes(db: DatabaseSession, _user: CurrentUser):
    return recipe_service.list_recipes(db)


@router.get("/{recipe_id}", response_model=RecipeResponse)
def get_recipe(recipe_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return recipe_service.get_recipe(db, recipe_id)


@router.post("", response_model=RecipeResponse, status_code=201)
def create_recipe(payload: RecipeCreate, db: DatabaseSession, current_user: CurrentUser):
    return recipe_service.create_recipe(db, payload, current_user.id)


@router.patch("/{recipe_id}", response_model=RecipeResponse)
def update_recipe(
    recipe_id: uuid.UUID, payload: RecipeUpdate, db: DatabaseSession, _user: CurrentUser
):
    return recipe_service.update_recipe(db, recipe_id, payload)


@router.get("/{recipe_id}/versions", response_model=list[RecipeVersionResponse])
def list_versions(recipe_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return recipe_service.list_versions(db, recipe_id)


@router.post("/{recipe_id}/versions", response_model=RecipeVersionResponse, status_code=201)
def create_version(
    recipe_id: uuid.UUID,
    payload: RecipeVersionCreate,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    return recipe_service.create_recipe_version(db, recipe_id, payload, current_user.id)


@router.get("/{recipe_id}/versions/{version_id}", response_model=RecipeVersionResponse)
def get_version(
    recipe_id: uuid.UUID, version_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser
):
    return recipe_service.get_version(db, recipe_id, version_id)


@router.get(
    "/{recipe_id}/versions/{version_id}/cost-estimate",
    response_model=RecipeCostEstimate,
)
def version_cost_estimate(
    recipe_id: uuid.UUID, version_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser
):
    return recipe_service.cost_estimate(db, recipe_id, version_id)

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.deps import CurrentUser, DatabaseSession, get_client_ip
from app.schemas.animal import (
    AnimalCreate,
    AnimalHistoryEntry,
    AnimalListResponse,
    AnimalResponse,
    AnimalStatus,
    AnimalStatusUpdate,
    AnimalUpdate,
    ProductionPurpose,
    SortOrder,
)
from app.services import animals as animal_service

router = APIRouter(prefix="/api/v1/animals", tags=["animals"])


@router.get("", response_model=AnimalListResponse)
def list_animals(
    db: DatabaseSession,
    _current_user: CurrentUser,
    q: Annotated[str | None, Query(max_length=100)] = None,
    status: AnimalStatus | None = None,
    production_purpose: ProductionPurpose | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=animal_service.MAX_PAGE_SIZE)] = 20,
    sort_by: Annotated[
        str, Query(pattern="^(code|name|birth_date|status|created_at|updated_at)$")
    ] = "code",
    sort_order: SortOrder = "asc",
) -> AnimalListResponse:
    animals, total = animal_service.list_animals(
        db,
        q=q,
        status=status,
        production_purpose=production_purpose,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return AnimalListResponse(
        items=[animal_service.serialize_animal(animal) for animal in animals],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=AnimalResponse, status_code=201)
def create_animal(
    payload: AnimalCreate,
    request: Request,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> AnimalResponse:
    animal = animal_service.create_animal(
        db,
        payload,
        user_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    return animal_service.serialize_animal(animal)


@router.get("/{animal_id}", response_model=AnimalResponse)
def get_animal(
    animal_id: uuid.UUID,
    db: DatabaseSession,
    _current_user: CurrentUser,
) -> AnimalResponse:
    animal = animal_service.get_animal(db, animal_id)
    return animal_service.serialize_animal(animal)


@router.patch("/{animal_id}", response_model=AnimalResponse)
def update_animal(
    animal_id: uuid.UUID,
    payload: AnimalUpdate,
    request: Request,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> AnimalResponse:
    animal = animal_service.update_animal(
        db,
        animal_id,
        payload,
        user_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    return animal_service.serialize_animal(animal)


@router.post("/{animal_id}/status", response_model=AnimalResponse)
def change_animal_status(
    animal_id: uuid.UUID,
    payload: AnimalStatusUpdate,
    request: Request,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> AnimalResponse:
    animal = animal_service.change_status(
        db,
        animal_id,
        payload,
        user_id=current_user.id,
        ip_address=get_client_ip(request),
    )
    return animal_service.serialize_animal(animal)


@router.get("/{animal_id}/history", response_model=list[AnimalHistoryEntry])
def get_animal_history(
    animal_id: uuid.UUID,
    db: DatabaseSession,
    _current_user: CurrentUser,
) -> list[AnimalHistoryEntry]:
    return animal_service.get_animal_history(db, animal_id)

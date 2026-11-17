from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.deps import CurrentUser, DatabaseSession
from app.schemas.feeding import (
    FeedingProgramCreate,
    FeedingProgramResponse,
    FeedingProgramUpdate,
    FeedingStageCreate,
    FeedingStageUpdate,
)
from app.services import feeding as feeding_service

router = APIRouter(prefix="/api/v1", tags=["feeding-programs"])


@router.get("/feeding-programs", response_model=list[FeedingProgramResponse])
def list_programs(db: DatabaseSession, _user: CurrentUser):
    return feeding_service.list_programs(db)


@router.post("/feeding-programs", response_model=FeedingProgramResponse, status_code=201)
def create_program(payload: FeedingProgramCreate, db: DatabaseSession, _user: CurrentUser):
    return feeding_service.create_program(db, payload)


@router.get("/feeding-programs/{program_id}", response_model=FeedingProgramResponse)
def get_program(program_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return feeding_service.get_program(db, program_id)


@router.patch("/feeding-programs/{program_id}", response_model=FeedingProgramResponse)
def update_program(
    program_id: uuid.UUID, payload: FeedingProgramUpdate, db: DatabaseSession, _user: CurrentUser
):
    return feeding_service.update_program(db, program_id, payload)


@router.post("/feeding-programs/{program_id}/activate", response_model=FeedingProgramResponse)
def activate_program(program_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return feeding_service.activate_program(db, program_id)


@router.post(
    "/feeding-programs/{program_id}/stages",
    response_model=FeedingProgramResponse,
    status_code=201,
)
def create_stage(
    program_id: uuid.UUID, payload: FeedingStageCreate, db: DatabaseSession, _user: CurrentUser
):
    return feeding_service.create_stage(db, program_id, payload)


@router.patch("/feeding-stages/{stage_id}", response_model=FeedingProgramResponse)
def update_stage(
    stage_id: uuid.UUID, payload: FeedingStageUpdate, db: DatabaseSession, _user: CurrentUser
):
    return feeding_service.update_stage(db, stage_id, payload)

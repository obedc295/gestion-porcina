from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DatabaseSession
from app.schemas.feeding import (
    FeedingRecordCorrectRequest,
    FeedingRecordCreate,
    FeedingRecordListResponse,
    FeedingRecordResponse,
    FeedingRecordVoidRequest,
    FeedingSuggestionResponse,
    FeedingSummaryResponse,
)
from app.services import feeding as feeding_service

router = APIRouter(prefix="/api/v1", tags=["feeding"])


@router.get("/feeding-records", response_model=FeedingRecordListResponse)
def list_records(
    db: DatabaseSession,
    _user: CurrentUser,
    animal_id: uuid.UUID | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    status: Annotated[str | None, Query(pattern="^(posted|voided)$")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return feeding_service.list_records(
        db,
        animal_id=animal_id,
        from_date=from_date,
        to_date=to_date,
        status=status,
        page=page,
        page_size=page_size,
    )


@router.post("/feeding-records", response_model=FeedingRecordResponse, status_code=201)
def create_record(payload: FeedingRecordCreate, db: DatabaseSession, current_user: CurrentUser):
    return feeding_service.create_record(db, payload, current_user.id)


@router.get("/feeding-records/{record_id}", response_model=FeedingRecordResponse)
def get_record(record_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return feeding_service.get_record(db, record_id)


@router.post("/feeding-records/{record_id}/void", response_model=FeedingRecordResponse)
def void_record(
    record_id: uuid.UUID,
    payload: FeedingRecordVoidRequest,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    return feeding_service.void_record(db, record_id, payload.reason, current_user.id)


@router.post(
    "/feeding-records/{record_id}/correct",
    response_model=FeedingRecordResponse,
    status_code=201,
)
def correct_record(
    record_id: uuid.UUID,
    payload: FeedingRecordCorrectRequest,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    return feeding_service.correct_record(
        db, record_id, payload.record, payload.reason, current_user.id
    )


@router.get("/feeding/summary", response_model=FeedingSummaryResponse)
def feeding_summary(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
):
    return feeding_service.summary(
        db, from_date=from_date, to_date=to_date, animal_id=animal_id, stage_id=stage_id
    )


@router.get("/feeding/suggestions", response_model=FeedingSuggestionResponse)
def feeding_suggestions(
    db: DatabaseSession,
    _user: CurrentUser,
    on_date: Annotated[date, Query(alias="date")],
    animal_ids: Annotated[list[uuid.UUID] | None, Query()] = None,
):
    return feeding_service.suggestions(db, on_date, animal_ids)

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter

from app.api.deps import CurrentUser, DatabaseSession
from app.schemas.expense import (
    AnimalCostsReportResponse,
    AnimalFeedingCostsResponse,
)
from app.services import reports as reports_service

router = APIRouter(prefix="/api/v1", tags=["reports"])


@router.get("/reports/animal-costs", response_model=AnimalCostsReportResponse)
def animal_costs_report(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    animal_id: uuid.UUID | None = None,
    stage_id: uuid.UUID | None = None,
):
    return reports_service.animal_costs_report(
        db,
        from_date=from_date,
        to_date=to_date,
        animal_id=animal_id,
        stage_id=stage_id,
    )


@router.get("/animals/{animal_id}/feeding-costs", response_model=AnimalFeedingCostsResponse)
def animal_feeding_costs(
    animal_id: uuid.UUID,
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
):
    return reports_service.animal_feeding_costs(db, animal_id, from_date=from_date, to_date=to_date)

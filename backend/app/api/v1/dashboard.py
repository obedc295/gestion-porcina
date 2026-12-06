from __future__ import annotations

from datetime import date

from fastapi import APIRouter

from app.api.deps import CurrentUser, DatabaseSession
from app.schemas.dashboard import DashboardSummaryResponse
from app.services import dashboard as dashboard_service

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def dashboard_summary(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
):
    """Indicadores del panel principal (solo lectura)."""
    return dashboard_service.summary(db, from_date=from_date, to_date=to_date)

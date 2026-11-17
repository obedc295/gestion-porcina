from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.deps import CurrentUser, DatabaseSession, get_client_ip
from app.schemas.expense import (
    ExpenseCategoryCreate,
    ExpenseCategoryResponse,
    ExpenseCategoryUpdate,
    ExpenseCreate,
    ExpenseListResponse,
    ExpenseResponse,
    ExpenseUpdate,
    ExpenseVoidRequest,
)
from app.services import expenses as expenses_service

router = APIRouter(prefix="/api/v1", tags=["expenses"])


@router.get("/expense-categories", response_model=list[ExpenseCategoryResponse])
def list_categories(
    db: DatabaseSession,
    _user: CurrentUser,
    include_inactive: bool = True,
):
    return expenses_service.list_categories(db, include_inactive=include_inactive)


@router.post("/expense-categories", response_model=ExpenseCategoryResponse, status_code=201)
def create_category(payload: ExpenseCategoryCreate, db: DatabaseSession, _user: CurrentUser):
    return expenses_service.create_category(db, payload)


@router.patch("/expense-categories/{category_id}", response_model=ExpenseCategoryResponse)
def update_category(
    category_id: uuid.UUID,
    payload: ExpenseCategoryUpdate,
    db: DatabaseSession,
    _user: CurrentUser,
):
    return expenses_service.update_category(db, category_id, payload)


@router.get("/expenses", response_model=ExpenseListResponse)
def list_expenses(
    db: DatabaseSession,
    _user: CurrentUser,
    from_date: date | None = None,
    to_date: date | None = None,
    category_id: uuid.UUID | None = None,
    animal_id: uuid.UUID | None = None,
    status: Annotated[str | None, Query(pattern="^(posted|voided)$")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return expenses_service.list_expenses(
        db,
        from_date=from_date,
        to_date=to_date,
        category_id=category_id,
        animal_id=animal_id,
        status=status,
        page=page,
        page_size=page_size,
    )


@router.post("/expenses", response_model=ExpenseResponse, status_code=201)
def create_expense(
    payload: ExpenseCreate, request: Request, db: DatabaseSession, current_user: CurrentUser
):
    return expenses_service.create_expense(
        db, payload, user_id=current_user.id, ip_address=get_client_ip(request)
    )


@router.get("/expenses/{expense_id}", response_model=ExpenseResponse)
def get_expense(expense_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return expenses_service.get_expense(db, expense_id)


@router.patch("/expenses/{expense_id}", response_model=ExpenseResponse)
def update_expense(
    expense_id: uuid.UUID,
    payload: ExpenseUpdate,
    request: Request,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    return expenses_service.update_expense(
        db,
        expense_id,
        payload,
        user_id=current_user.id,
        ip_address=get_client_ip(request),
    )


@router.post("/expenses/{expense_id}/void", response_model=ExpenseResponse)
def void_expense(
    expense_id: uuid.UUID,
    payload: ExpenseVoidRequest,
    request: Request,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    return expenses_service.void_expense(
        db,
        expense_id,
        payload.reason,
        user_id=current_user.id,
        ip_address=get_client_ip(request),
    )


@router.get("/expenses/{expense_id}/history")
def expense_history(expense_id: uuid.UUID, db: DatabaseSession, _user: CurrentUser):
    return expenses_service.expense_history(db, expense_id)

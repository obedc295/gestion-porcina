from fastapi import APIRouter, Request, Response

from app.api.deps import (
    ACCESS_TOKEN_COOKIE,
    REFRESH_TOKEN_COOKIE,
    CurrentUser,
    DatabaseSession,
    get_client_ip,
)
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.schemas.auth import ChangePasswordRequest, LoginRequest, UserResponse
from app.services import auth as auth_service

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE,
        value=access_token,
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=REFRESH_TOKEN_COOKIE,
        value=refresh_token,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/v1/auth",
    )


def _clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        ACCESS_TOKEN_COOKIE, path="/", httponly=True, secure=settings.cookie_secure, samesite="lax"
    )
    response.delete_cookie(
        REFRESH_TOKEN_COOKIE,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: DatabaseSession,
) -> UserResponse:
    ip_address = get_client_ip(request)
    auth_service.check_login_rate_limit(ip_address)
    try:
        user, access_token, refresh_token = auth_service.login(
            db, payload.username, payload.password, ip_address
        )
    except AppError as exc:
        if exc.code == "invalid_credentials":
            auth_service.record_login_failure(ip_address)
        raise
    auth_service.clear_login_failures(ip_address)
    _set_auth_cookies(response, access_token, refresh_token)
    return UserResponse.model_validate(user)


@router.post("/refresh", response_model=UserResponse)
def refresh(
    request: Request,
    response: Response,
    db: DatabaseSession,
) -> UserResponse:
    refresh_token = request.cookies.get(REFRESH_TOKEN_COOKIE)
    if not refresh_token:
        _clear_auth_cookies(response)
        raise AppError(
            "missing_refresh_token",
            "No hay una sesión activa.",
            status_code=401,
        )
    try:
        user, access_token, new_refresh_token = auth_service.refresh_session(
            db, refresh_token, get_client_ip(request)
        )
    except AppError:
        _clear_auth_cookies(response)
        raise
    _set_auth_cookies(response, access_token, new_refresh_token)
    return UserResponse.model_validate(user)


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    db: DatabaseSession,
) -> None:
    auth_service.logout(
        db,
        request.cookies.get(REFRESH_TOKEN_COOKIE),
        get_client_ip(request),
    )
    _clear_auth_cookies(response)


@router.get("/me", response_model=UserResponse)
def me(current_user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post("/change-password", status_code=204)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> None:
    auth_service.change_password(
        db,
        current_user,
        payload.current_password,
        payload.new_password,
        get_client_ip(request),
    )
    _clear_auth_cookies(response)

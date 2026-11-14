import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.security import ACCESS_TOKEN_TYPE, decode_token
from app.models import AuthSession, User

ACCESS_TOKEN_COOKIE = "access_token"
REFRESH_TOKEN_COOKIE = "refresh_token"


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _extract_access_token(request: Request) -> str:
    token = request.cookies.get(ACCESS_TOKEN_COOKIE)
    if token:
        return token

    authorization = request.headers.get("Authorization", "")
    scheme, _, credentials = authorization.partition(" ")
    if scheme.lower() == "bearer" and credentials.strip():
        return credentials.strip()

    raise AppError(
        "not_authenticated",
        "No autenticado.",
        status_code=401,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(request: Request, db: Annotated[Session, Depends(get_db)]) -> User:
    token = _extract_access_token(request)
    payload = decode_token(token, ACCESS_TOKEN_TYPE)
    try:
        user_id = uuid.UUID(str(payload["sub"]))
        session_id = uuid.UUID(str(payload["sid"]))
    except (KeyError, ValueError) as exc:
        raise AppError(
            "not_authenticated",
            "No autenticado.",
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(User, user_id)
    session = db.get(AuthSession, session_id)
    if (
        user is None
        or not user.is_active
        or session is None
        or session.user_id != user.id
        or session.revoked_at is not None
        or session.expires_at <= datetime.now(UTC)
    ):
        raise AppError(
            "not_authenticated",
            "No autenticado.",
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
DatabaseSession = Annotated[Session, Depends(get_db)]

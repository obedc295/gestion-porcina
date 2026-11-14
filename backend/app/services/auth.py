import time
import uuid
from collections import deque
from datetime import UTC, datetime
from threading import Lock

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import (
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_password,
)
from app.models import AuditLog, AuthSession, User

_login_attempts: dict[str, deque[float]] = {}
_login_attempts_lock = Lock()
_DUMMY_PASSWORD_HASH = hash_password("dummy-password-not-used-for-login")


def reset_login_rate_limit() -> None:
    with _login_attempts_lock:
        _login_attempts.clear()


def _prune_attempts(attempts: deque[float], now: float, window_seconds: int) -> None:
    while attempts and now - attempts[0] > window_seconds:
        attempts.popleft()


def check_login_rate_limit(ip_address: str) -> None:
    settings = get_settings()
    now = time.monotonic()
    with _login_attempts_lock:
        attempts = _login_attempts.get(ip_address)
        if not attempts:
            return
        _prune_attempts(attempts, now, settings.login_window_seconds)
        if len(attempts) >= settings.login_max_attempts:
            retry_after = max(1, int(settings.login_window_seconds - (now - attempts[0])))
            raise AppError(
                "too_many_attempts",
                "Demasiados intentos de inicio de sesión. Inténtalo más tarde.",
                status_code=429,
                headers={"Retry-After": str(retry_after)},
            )


def record_login_failure(ip_address: str) -> None:
    settings = get_settings()
    now = time.monotonic()
    with _login_attempts_lock:
        attempts = _login_attempts.setdefault(ip_address, deque())
        _prune_attempts(attempts, now, settings.login_window_seconds)
        attempts.append(now)


def clear_login_failures(ip_address: str) -> None:
    with _login_attempts_lock:
        _login_attempts.pop(ip_address, None)


def validate_password(password: str, username: str) -> None:
    settings = get_settings()
    issues: list[dict[str, str]] = []
    if len(password) < settings.password_min_length:
        issues.append(
            {
                "field": "password",
                "message": (
                    f"La contraseña debe tener al menos {settings.password_min_length} caracteres."
                ),
            }
        )
    if len(password) > 200:
        issues.append(
            {"field": "password", "message": "La contraseña no debe superar 200 caracteres."}
        )
    if username and password.lower() == username.lower():
        issues.append(
            {
                "field": "password",
                "message": "La contraseña no puede ser igual al nombre de usuario.",
            }
        )
    if issues:
        raise AppError(
            "weak_password",
            "La contraseña no cumple la política mínima.",
            status_code=422,
            details=issues,
        )


def get_user_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    return db.get(User, user_id)


def get_user_by_username(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


def create_user(db: Session, username: str, password: str) -> User:
    normalized_username = username.strip()
    if not normalized_username:
        raise AppError(
            "invalid_username",
            "El nombre de usuario es obligatorio.",
            status_code=422,
            details=[{"field": "username", "message": "El nombre de usuario es obligatorio."}],
        )
    if len(normalized_username) > 50:
        raise AppError(
            "invalid_username",
            "El nombre de usuario es demasiado largo.",
            status_code=422,
            details=[{"field": "username", "message": "Máximo 50 caracteres."}],
        )
    validate_password(password, normalized_username)
    if get_user_by_username(db, normalized_username) is not None:
        raise AppError(
            "username_taken",
            "El nombre de usuario ya está registrado.",
            status_code=409,
        )

    user = User(username=normalized_username, password_hash=hash_password(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            "username_taken",
            "El nombre de usuario ya está registrado.",
            status_code=409,
        ) from exc
    db.refresh(user)
    return user


def authenticate_user(db: Session, username: str, password: str) -> User:
    user = get_user_by_username(db, username)
    if user is None:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        raise AppError(
            "invalid_credentials",
            "Usuario o contraseña incorrectos.",
            status_code=401,
        )
    if not verify_password(password, user.password_hash):
        raise AppError(
            "invalid_credentials",
            "Usuario o contraseña incorrectos.",
            status_code=401,
        )
    if not user.is_active:
        raise AppError(
            "account_inactive",
            "La cuenta está inactiva.",
            status_code=403,
        )
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    return user


def login(db: Session, username: str, password: str, ip_address: str) -> tuple[User, str, str]:
    user = authenticate_user(db, username, password)
    refresh_token, refresh_expires_at = create_refresh_token(user.id)
    session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_token(refresh_token),
        expires_at=refresh_expires_at,
    )
    db.add(session)
    db.flush()
    access_token = create_access_token(user.id, session.id)
    now = datetime.now(UTC)

    user.last_login_at = now
    db.add(
        AuditLog(
            user_id=user.id,
            action="auth.login",
            entity_type="user",
            entity_id=user.id,
            after_data={"username": user.username},
            ip_address=ip_address,
        )
    )
    db.commit()
    db.refresh(user)
    return user, access_token, refresh_token


def refresh_session(db: Session, refresh_token: str, ip_address: str) -> tuple[User, str, str]:
    payload = decode_token(refresh_token, REFRESH_TOKEN_TYPE)
    token_hash = hash_token(refresh_token)
    session = db.scalar(
        select(AuthSession).where(AuthSession.refresh_token_hash == token_hash).with_for_update()
    )
    now = datetime.now(UTC)
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise AppError(
            "invalid_refresh_token",
            "La sesión es inválida o ha expirado.",
            status_code=401,
        )

    user = get_user_by_id(db, uuid.UUID(str(payload["sub"])))
    if user is None or not user.is_active or user.id != session.user_id:
        raise AppError(
            "invalid_refresh_token",
            "La sesión es inválida o ha expirado.",
            status_code=401,
        )

    session.revoked_at = now
    new_refresh_token, new_expires_at = create_refresh_token(user.id)
    new_session = AuthSession(
        user_id=user.id,
        refresh_token_hash=hash_token(new_refresh_token),
        expires_at=new_expires_at,
    )
    db.add(new_session)
    db.flush()
    new_access_token = create_access_token(user.id, new_session.id)
    db.add(
        AuditLog(
            user_id=user.id,
            action="auth.refresh",
            entity_type="user",
            entity_id=user.id,
            ip_address=ip_address,
        )
    )
    db.commit()
    return user, new_access_token, new_refresh_token


def logout(db: Session, refresh_token: str | None, ip_address: str) -> None:
    if not refresh_token:
        return
    try:
        decode_token(refresh_token, REFRESH_TOKEN_TYPE)
    except AppError:
        return

    session = db.scalar(
        select(AuthSession).where(AuthSession.refresh_token_hash == hash_token(refresh_token))
    )
    if session is None:
        return
    if session.revoked_at is None:
        session.revoked_at = datetime.now(UTC)
        db.add(
            AuditLog(
                user_id=session.user_id,
                action="auth.logout",
                entity_type="user",
                entity_id=session.user_id,
                ip_address=ip_address,
            )
        )
        db.commit()


def revoke_all_sessions(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def change_password(
    db: Session,
    user: User,
    current_password: str,
    new_password: str,
    ip_address: str,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise AppError(
            "invalid_current_password",
            "La contraseña actual es incorrecta.",
            status_code=400,
        )
    validate_password(new_password, user.username)
    if verify_password(new_password, user.password_hash):
        raise AppError(
            "password_reused",
            "La nueva contraseña debe ser diferente a la actual.",
            status_code=422,
        )

    user.password_hash = hash_password(new_password)
    revoke_all_sessions(db, user.id)
    db.add(
        AuditLog(
            user_id=user.id,
            action="auth.change_password",
            entity_type="user",
            entity_id=user.id,
            ip_address=ip_address,
        )
    )
    db.commit()

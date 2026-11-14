import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.exceptions import AppError
from app.main import app
from app.models import AuthSession, User
from app.services.auth import create_user

ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "ContrasenaSegura123"


def _login(client: TestClient, password: str = ADMIN_PASSWORD):
    return client.post(
        "/api/v1/auth/login",
        json={"username": ADMIN_USERNAME, "password": password},
    )


def test_private_endpoint_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


def test_login_sets_http_only_cookies_and_returns_user(
    client: TestClient, admin_user: User
) -> None:
    response = _login(client)

    assert response.status_code == 200
    assert response.json()["username"] == ADMIN_USERNAME
    assert "password_hash" not in response.json()
    assert response.json()["last_login_at"] is not None

    set_cookie_headers = response.headers.get_list("set-cookie")
    assert len(set_cookie_headers) == 2
    assert all("httponly" in header.lower() for header in set_cookie_headers)
    assert all("samesite=lax" in header.lower() for header in set_cookie_headers)
    assert client.cookies.get("access_token")
    assert client.cookies.get("refresh_token")

    me_response = client.get("/api/v1/auth/me")
    assert me_response.status_code == 200
    assert me_response.json()["username"] == ADMIN_USERNAME


def test_invalid_credentials_are_rejected_without_user_enumeration(
    client: TestClient, admin_user: User
) -> None:
    wrong_password = _login(client, "ContrasenaIncorrecta123")
    unknown_user = client.post(
        "/api/v1/auth/login",
        json={"username": "no-existe", "password": ADMIN_PASSWORD},
    )

    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()
    assert wrong_password.json()["error"]["code"] == "invalid_credentials"


def test_password_is_not_stored_in_plain_text(client: TestClient, admin_user: User) -> None:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == ADMIN_USERNAME))

    assert user is not None
    assert user.password_hash != ADMIN_PASSWORD
    assert user.password_hash.startswith("$argon2id$")


def test_refresh_token_rotates_and_rejects_reuse(client: TestClient, admin_user: User) -> None:
    assert _login(client).status_code == 200
    old_access_token = client.cookies.get("access_token")
    old_refresh_token = client.cookies.get("refresh_token")
    assert old_access_token
    assert old_refresh_token

    refresh_response = client.post("/api/v1/auth/refresh")

    assert refresh_response.status_code == 200
    new_refresh_token = client.cookies.get("refresh_token")
    assert new_refresh_token
    assert new_refresh_token != old_refresh_token

    with TestClient(app) as other_client:
        old_access_response = other_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {old_access_token}"},
        )
        assert old_access_response.status_code == 401
        other_client.cookies.set("refresh_token", old_refresh_token, path="/api/v1/auth")
        reuse_response = other_client.post("/api/v1/auth/refresh")

    assert reuse_response.status_code == 401
    assert reuse_response.json()["error"]["code"] == "invalid_refresh_token"


def test_logout_revokes_refresh_session_and_clears_cookies(
    client: TestClient, admin_user: User
) -> None:
    assert _login(client).status_code == 200
    access_token = client.cookies.get("access_token")
    assert access_token

    logout_response = client.post("/api/v1/auth/logout")

    assert logout_response.status_code == 204
    assert client.cookies.get("access_token") is None
    assert client.cookies.get("refresh_token") is None
    assert client.get("/api/v1/auth/me").status_code == 401

    with TestClient(app) as other_client:
        revoked_access_response = other_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
    assert revoked_access_response.status_code == 401

    with SessionLocal() as db:
        session = db.scalar(select(AuthSession))
        assert session is not None
        assert session.revoked_at is not None


def test_change_password_revokes_sessions_and_requires_new_password(
    client: TestClient, admin_user: User
) -> None:
    assert _login(client).status_code == 200
    old_access_token = client.cookies.get("access_token")
    assert old_access_token
    new_password = "NuevaContrasena456"

    change_response = client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": ADMIN_PASSWORD,
            "new_password": new_password,
        },
    )

    assert change_response.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    assert _login(client, ADMIN_PASSWORD).status_code == 401
    assert _login(client, new_password).status_code == 200

    with TestClient(app) as other_client:
        revoked_access_response = other_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {old_access_token}"},
        )
    assert revoked_access_response.status_code == 401


def test_login_rate_limit_blocks_repeated_failures(client: TestClient, admin_user: User) -> None:
    settings = get_settings()

    for _ in range(settings.login_max_attempts):
        assert _login(client, "ContrasenaIncorrecta123").status_code == 401

    blocked_response = _login(client, "ContrasenaIncorrecta123")

    assert blocked_response.status_code == 429
    assert blocked_response.json()["error"]["code"] == "too_many_attempts"
    assert "Retry-After" in blocked_response.headers


def test_access_token_is_accepted_from_authorization_header(
    client: TestClient, admin_user: User
) -> None:
    assert _login(client).status_code == 200
    access_token = client.cookies.get("access_token")
    assert access_token

    with TestClient(app) as other_client:
        response = other_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )

    assert response.status_code == 200
    assert response.json()["username"] == ADMIN_USERNAME


def test_refresh_requires_cookie(client: TestClient) -> None:
    response = client.post("/api/v1/auth/refresh")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "missing_refresh_token"


def test_weak_password_and_duplicate_user_are_rejected(admin_user: User) -> None:
    with SessionLocal() as db, pytest.raises(AppError) as weak_password_error:
        create_user(db, "debil", "corta")

    assert weak_password_error.value.code == "weak_password"

    with SessionLocal() as db, pytest.raises(AppError) as duplicate_error:
        create_user(db, ADMIN_USERNAME, ADMIN_PASSWORD)

    assert duplicate_error.value.code == "username_taken"


def test_validation_errors_use_uniform_format(client: TestClient) -> None:
    response = client.post("/api/v1/auth/login", json={"username": ADMIN_USERNAME})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["message"] == "Datos inválidos."
    assert body["error"]["details"][0]["field"] == "password"


def test_not_found_uses_uniform_format(client: TestClient) -> None:
    response = client.get("/api/v1/no-existe")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Recurso no encontrado."}}

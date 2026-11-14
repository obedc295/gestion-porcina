from fastapi.testclient import TestClient

from app.api.v1 import health
from app.main import app

client = TestClient(app)


def test_liveness() -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_ok(monkeypatch) -> None:
    monkeypatch.setattr(health.database, "check_database", lambda: True)

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_readiness_database_unavailable(monkeypatch) -> None:
    def fail() -> bool:
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(health.database, "check_database", fail)

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unavailable"}

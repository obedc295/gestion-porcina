import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from alembic import command

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://porcina:change-me@localhost:5432/gestion_porcina_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["SECRET_KEY"] = "test-secret-key-with-at-least-32-characters"

from app.core.database import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.auth import create_user, reset_login_rate_limit  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _admin_engine():
    url = make_url(TEST_DATABASE_URL)
    return create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")


def _terminate_connections(connection, database: str) -> None:
    connection.execute(
        text(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname = :database AND pid <> pg_backend_pid()"
        ),
        {"database": database},
    )


@pytest.fixture(scope="session", autouse=True)
def prepare_database() -> Generator[None, None, None]:
    url = make_url(TEST_DATABASE_URL)
    database = url.database
    assert database
    admin_engine = _admin_engine()
    with admin_engine.connect() as connection:
        _terminate_connections(connection, database)
        connection.execute(text(f'DROP DATABASE IF EXISTS "{database}"'))
        connection.execute(text(f'CREATE DATABASE "{database}"'))

    alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    alembic_config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(alembic_config, "head")

    yield

    engine.dispose()
    with admin_engine.connect() as connection:
        _terminate_connections(connection, database)
        connection.execute(text(f'DROP DATABASE IF EXISTS "{database}"'))
    admin_engine.dispose()


@pytest.fixture(autouse=True)
def reset_authentication_state() -> Generator[None, None, None]:
    reset_login_rate_limit()
    yield
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE TABLE animal_stage_assignments, animals, "
                "audit_logs, auth_sessions, users, ingredients, suppliers, "
                "feed_products, recipes, feeding_record_animals, feeding_records, "
                "feeding_stages, feeding_programs, expenses, expense_categories "
                "CASCADE"
            )
        )
    reset_login_rate_limit()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_user():
    with SessionLocal() as db:
        return create_user(db, "admin", "ContrasenaSegura123")

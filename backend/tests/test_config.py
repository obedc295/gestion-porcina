import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_insecure_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(app_env="production", secret_key="change-me")


def test_production_requires_long_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(app_env="production", secret_key="x" * 31)


def test_production_uses_secure_cookies() -> None:
    settings = Settings(app_env="production", secret_key="x" * 32)

    assert settings.cookie_secure is True


def test_development_does_not_require_secure_cookie() -> None:
    settings = Settings(app_env="development", secret_key="change-me")

    assert settings.cookie_secure is False

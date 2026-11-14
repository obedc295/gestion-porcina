from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = "development"
    app_timezone: str = "America/Tegucigalpa"
    default_currency: str = "HNL"
    database_url: str = "postgresql+psycopg://porcina:change-me@localhost:5432/gestion_porcina"
    cors_origins: str = "http://localhost:5173"

    secret_key: str = "change-me"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    password_min_length: int = 12
    login_max_attempts: int = 5
    login_window_seconds: int = 300

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def cookie_secure(self) -> bool:
        return self.is_production

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.is_production:
            insecure_values = {"", "change-me", "changeme", "secret"}
            if self.secret_key.strip().lower() in insecure_values:
                raise ValueError("SECRET_KEY debe configurarse con un valor seguro en producción")
            if len(self.secret_key) < 32:
                raise ValueError("SECRET_KEY debe tener al menos 32 caracteres en producción")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

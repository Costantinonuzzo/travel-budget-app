from enum import StrEnum
from functools import lru_cache
from typing import Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-insecure-secret-change-me-0000000000"  # noqa: S105
DEV_DB_PASSWORD = "travel_dev_password"  # noqa: S105


class AppEnv(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: AppEnv = AppEnv.DEVELOPMENT
    app_name: str = "Travel Budget App API"
    debug: bool = False
    log_level: str = "INFO"

    database_url: str = (
        f"postgresql+asyncpg://travel_app:{DEV_DB_PASSWORD}@127.0.0.1:5432/travel_budget"
    )

    jwt_secret_key: str = DEV_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "travel-budget-api"
    jwt_audience: str = "travel-budget-web"
    access_token_expire_minutes: int = Field(default=30, ge=5, le=60)
    refresh_token_expire_days: int = Field(default=14, ge=1, le=30)
    # Un refresh token appena ruotato, se riusato entro questa finestra, è trattato come
    # una corsa tra schede del browser e non come furto (niente revoca della famiglia).
    refresh_reuse_grace_seconds: int = Field(default=20, ge=0, le=120)

    cookie_secure: bool = False
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @property
    def is_production(self) -> bool:
        return self.app_env is AppEnv.PRODUCTION

    @model_validator(mode="after")
    def _enforce_production_safety(self) -> Self:
        """In produzione l'app non deve partire con valori di sviluppo o insicuri."""
        if not self.is_production:
            return self

        problems: list[str] = []
        if self.jwt_secret_key == DEV_JWT_SECRET or len(self.jwt_secret_key) < 32:
            problems.append("JWT_SECRET_KEY mancante, di sviluppo o più corta di 32 caratteri")
        if self.jwt_algorithm != "HS256":
            problems.append("JWT_ALGORITHM deve essere HS256")
        if DEV_DB_PASSWORD in self.database_url:
            problems.append("DATABASE_URL usa la password di sviluppo")
        if self.debug:
            problems.append("DEBUG deve essere false")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE deve essere true")
        if not self.cors_origins or any(
            o == "*" or not o.startswith("https://") for o in self.cors_origins
        ):
            problems.append("CORS_ORIGINS deve elencare solo origini https:// esplicite")

        if problems:
            raise ValueError("Configurazione di produzione non sicura: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

from typing import Any

import pytest
from pydantic import ValidationError

from app.core.config import DEV_JWT_SECRET, AppEnv, Settings

STRONG_PRODUCTION: dict[str, Any] = {
    "app_env": "production",
    "debug": False,
    "jwt_secret_key": "a" * 64,
    "database_url": "postgresql+asyncpg://app:Str0ng-Pass@db.internal:5432/travel_budget",
    "cookie_secure": True,
    "cors_origins": ["https://app.example.com"],
}


def _settings(**overrides: Any) -> Settings:
    # _env_file=None: il test non deve dipendere da un eventuale .env locale
    return Settings(_env_file=None, **{**STRONG_PRODUCTION, **overrides})


def test_strong_production_configuration_is_accepted() -> None:
    settings = _settings()
    assert settings.app_env is AppEnv.PRODUCTION
    assert settings.is_production


@pytest.mark.parametrize(
    ("override", "expected_fragment"),
    [
        ({"jwt_secret_key": DEV_JWT_SECRET}, "JWT_SECRET_KEY"),
        ({"jwt_secret_key": "troppo-corta"}, "JWT_SECRET_KEY"),
        (
            {"database_url": "postgresql+asyncpg://u:travel_dev_password@h:5432/db"},
            "DATABASE_URL",
        ),
        ({"debug": True}, "DEBUG"),
        ({"cookie_secure": False}, "COOKIE_SECURE"),
        ({"cors_origins": ["*"]}, "CORS_ORIGINS"),
        ({"cors_origins": ["http://app.example.com"]}, "CORS_ORIGINS"),
    ],
)
def test_insecure_production_configuration_is_rejected(
    override: dict[str, Any], expected_fragment: str
) -> None:
    with pytest.raises(ValidationError, match=expected_fragment):
        _settings(**override)


def test_development_defaults_are_allowed_outside_production() -> None:
    settings = Settings(_env_file=None, app_env="development")
    assert settings.jwt_secret_key == DEV_JWT_SECRET


def test_localhost_and_loopback_are_equivalent_only_outside_production() -> None:
    dev = Settings(_env_file=None, app_env="development", cors_origins=["http://localhost:5173"])
    assert dev.trusted_origins == {"http://localhost:5173", "http://127.0.0.1:5173"}

    prod = _settings(cors_origins=["https://app.example.com"])
    assert prod.trusted_origins == {"https://app.example.com"}

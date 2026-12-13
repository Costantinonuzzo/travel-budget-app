from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_refresh_token
from app.models import RefreshToken, User

ORIGIN = {"Origin": "http://localhost:5173"}
PASSWORD = "viaggio-a-lisbona-2026"


async def register(client: AsyncClient, email: str = "marco@example.com", **extra: Any) -> Response:
    payload = {"email": email, "password": PASSWORD, "display_name": "Marco", **extra}
    return await client.post("/api/v1/auth/register", json=payload)


def refresh_cookie(response: Response) -> str:
    value = response.cookies.get("refresh_token")
    assert value, "il cookie refresh_token dovrebbe essere impostato"
    return value


def with_cookie(token: str | None, headers: dict[str, str] | None = None) -> dict[str, str]:
    """Header espliciti: il cookie jar del client viene svuotato per non mescolare sessioni."""
    result = dict(headers or {})
    if token:
        result["Cookie"] = f"refresh_token={token}"
    return result


async def refresh(client: AsyncClient, token: str | None) -> Response:
    client.cookies.clear()
    return await client.post("/api/v1/auth/refresh", headers=with_cookie(token, ORIGIN))


# ---------------------------------------------------------------- registrazione


async def test_register_returns_access_token_and_sets_httponly_cookie(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    response = await register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == settings.access_token_expire_minutes * 60
    assert body["user"]["email"] == "marco@example.com"
    assert "refresh_token" not in body  # il refresh token non va MAI nel JSON
    assert response.headers["cache-control"] == "no-store"

    set_cookie = response.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "path=/api/v1/auth" in set_cookie

    raw = refresh_cookie(response)
    stored = await db_session.scalar(select(RefreshToken.token_hash))
    assert stored == hash_refresh_token(raw)
    assert raw not in (stored or "")


async def test_register_normalizes_email_and_rejects_case_duplicates(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    first = await register(client, email="  Mario.Rossi@Example.COM ")
    assert first.status_code == 201
    assert first.json()["user"]["email"] == "mario.rossi@example.com"

    duplicate = await register(client, email="mario.rossi@example.com")
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"
    assert await db_session.scalar(select(func.count()).select_from(User)) == 1


async def test_password_is_stored_as_argon2_hash(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await register(client)
    password_hash = await db_session.scalar(select(User.password_hash))
    assert password_hash is not None
    assert password_hash.startswith("$argon2id$")
    assert PASSWORD not in password_hash


@pytest.mark.parametrize(
    ("password", "fragment"),
    [
        ("corta", "almeno 10"),
        ("password123", "più usate"),
        ("aaaaaaaaaaaa", "ripetuto"),
        ("marco.bianchi", "email"),
    ],
)
async def test_register_rejects_weak_passwords(
    client: AsyncClient, password: str, fragment: str
) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "marco.bianchi@example.com", "password": password, "display_name": "M"},
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    field = error["details"]["fields"][0]
    assert field["loc"] == ["body", "password"]
    assert fragment in field["msg"]
    assert password not in response.text


async def test_register_rejects_invalid_currency(client: AsyncClient) -> None:
    response = await register(client, preferred_currency="euro")
    assert response.status_code == 422


# ----------------------------------------------------------------------- login


async def test_login_with_valid_credentials(client: AsyncClient) -> None:
    await register(client)
    response = await client.post(
        "/api/v1/auth/login", json={"email": "MARCO@example.com", "password": PASSWORD}
    )
    assert response.status_code == 200
    assert response.json()["user"]["display_name"] == "Marco"
    assert refresh_cookie(response)


@pytest.mark.parametrize(
    ("email", "password"),
    [("marco@example.com", "password-sbagliata"), ("nessuno@example.com", PASSWORD)],
)
async def test_login_failure_does_not_reveal_whether_email_exists(
    client: AsyncClient, email: str, password: str
) -> None:
    await register(client)
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 401
    assert response.json()["error"] == {
        "code": "INVALID_CREDENTIALS",
        "message": "Email o password non corretti.",
        "details": {},
    }
    assert "set-cookie" not in response.headers


async def test_login_is_rate_limited_per_account(client: AsyncClient) -> None:
    await register(client)
    bad = {"email": "marco@example.com", "password": "password-sbagliata"}
    for _ in range(10):
        assert (await client.post("/api/v1/auth/login", json=bad)).status_code == 401

    limited = await client.post("/api/v1/auth/login", json=bad)
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMITED"
    assert int(limited.headers["retry-after"]) > 0


# --------------------------------------------------------------------- refresh


async def test_refresh_rotates_token(client: AsyncClient, db_session: AsyncSession) -> None:
    first = refresh_cookie(await register(client))

    response = await refresh(client, first)

    assert response.status_code == 200
    second = refresh_cookie(response)
    assert second != first
    assert response.json()["access_token"]

    old = await db_session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(first))
    )
    new = await db_session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(second))
    )
    assert old is not None and new is not None
    assert old.revoked_at is not None
    assert old.replaced_by == new.id
    assert old.family_id == new.family_id
    assert new.revoked_at is None


async def test_reusing_rotated_token_after_grace_revokes_whole_session(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "refresh_reuse_grace_seconds", 0)
    first = refresh_cookie(await register(client))
    second = refresh_cookie(await refresh(client, first))

    reuse = await refresh(client, first)  # un attaccante con il vecchio cookie
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "REFRESH_TOKEN_INVALID"

    # Anche il token legittimo più recente è stato revocato: si deve rifare login
    assert (await refresh(client, second)).status_code == 401


async def test_reuse_within_grace_window_keeps_newest_token_valid(client: AsyncClient) -> None:
    first = refresh_cookie(await register(client))
    second = refresh_cookie(await refresh(client, first))

    concurrent = await refresh(client, first)  # seconda scheda con il cookie vecchio
    assert concurrent.status_code == 401

    assert (await refresh(client, second)).status_code == 200


async def test_refresh_rejects_expired_token(client: AsyncClient, db_session: AsyncSession) -> None:
    token = refresh_cookie(await register(client))
    row = await db_session.scalar(select(RefreshToken))
    assert row is not None
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.flush()

    assert (await refresh(client, token)).status_code == 401


@pytest.mark.parametrize("token", [None, "inventato-di-sana-pianta"])
async def test_refresh_rejects_missing_or_unknown_cookie(
    client: AsyncClient, token: str | None
) -> None:
    response = await refresh(client, token)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "REFRESH_TOKEN_INVALID"


@pytest.mark.parametrize("headers", [{}, {"Origin": "https://sito-malevolo.example"}])
async def test_cookie_endpoints_reject_untrusted_origin(
    client: AsyncClient, headers: dict[str, str]
) -> None:
    registered = await register(client)
    token = refresh_cookie(registered)
    bearer = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    client.cookies.clear()
    for path in ("/api/v1/auth/refresh", "/api/v1/auth/logout", "/api/v1/auth/logout-all"):
        response = await client.post(path, headers=with_cookie(token, {**headers, **bearer}))
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "CSRF_ORIGIN_REJECTED"


# ---------------------------------------------------------------------- logout


async def test_logout_revokes_token_and_clears_cookie(client: AsyncClient) -> None:
    token = refresh_cookie(await register(client))
    client.cookies.clear()

    response = await client.post("/api/v1/auth/logout", headers=with_cookie(token, ORIGIN))

    assert response.status_code == 204
    assert 'refresh_token=""' in response.headers["set-cookie"]
    assert (await refresh(client, token)).status_code == 401


async def test_logout_all_revokes_every_session(client: AsyncClient) -> None:
    registered = await register(client)
    laptop = refresh_cookie(registered)
    phone_login = await client.post(
        "/api/v1/auth/login", json={"email": "marco@example.com", "password": PASSWORD}
    )
    phone = refresh_cookie(phone_login)
    access = phone_login.json()["access_token"]

    response = await client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {access}", **ORIGIN},
    )

    assert response.status_code == 204
    assert (await refresh(client, laptop)).status_code == 401
    assert (await refresh(client, phone)).status_code == 401

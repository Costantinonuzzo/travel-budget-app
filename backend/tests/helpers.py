"""Utility condivise dai test delle API."""

from dataclasses import dataclass
from typing import Any

from httpx import AsyncClient

PASSWORD = "viaggio-a-lisbona-2026"
ORIGIN = {"Origin": "http://localhost:5173"}


@dataclass(frozen=True)
class TestUser:
    __test__ = False  # non è una classe di test per pytest

    id: str
    email: str
    headers: dict[str, str]


async def create_user(client: AsyncClient, name: str = "Marco", **extra: Any) -> TestUser:
    email = f"{name.lower()}@example.com"
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": name, **extra},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    client.cookies.clear()  # ogni utente usa solo il proprio Bearer
    return TestUser(
        id=body["user"]["id"],
        email=email,
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )


async def create_trip(client: AsyncClient, owner: TestUser, **fields: Any) -> dict[str, Any]:
    payload = {"title": "Lisbona 2026", **fields}
    response = await client.post("/api/v1/trips", json=payload, headers=owner.headers)
    assert response.status_code == 201, response.text
    return dict(response.json())


async def join(
    client: AsyncClient, user: TestUser, invite_code: str, **fields: Any
) -> dict[str, Any]:
    response = await client.post(
        f"/api/v1/invites/{invite_code}/join", json=fields or None, headers=user.headers
    )
    assert response.status_code == 201, response.text
    return dict(response.json())

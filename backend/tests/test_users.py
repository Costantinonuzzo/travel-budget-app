from httpx import AsyncClient

from app.core.security import create_access_token

PASSWORD = "viaggio-a-lisbona-2026"


async def _access_token(client: AsyncClient) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "giulia@example.com", "password": PASSWORD, "display_name": "Giulia"},
    )
    return str(response.json()["access_token"])


async def test_me_requires_authentication(client: AsyncClient) -> None:
    response = await client.get("/api/v1/users/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.headers["www-authenticate"] == "Bearer"


async def test_me_rejects_tampered_or_unknown_tokens(client: AsyncClient) -> None:
    token = await _access_token(client)
    tampered = token[:-2] + ("AA" if token[-2:] != "AA" else "BB")
    ghost = create_access_token("00000000-0000-0000-0000-000000000000")
    for bad in (tampered, ghost, "non-un-jwt"):
        response = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {bad}"})
        assert response.status_code == 401


async def test_me_returns_profile(client: AsyncClient) -> None:
    token = await _access_token(client)
    response = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "giulia@example.com"
    assert body["preferred_currency"] == "EUR"
    assert "password_hash" not in body


async def test_update_me_changes_name_and_currency(client: AsyncClient) -> None:
    token = await _access_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    response = await client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"display_name": "  Giulia B. ", "preferred_currency": "USD"},
    )

    assert response.status_code == 200
    assert response.json()["display_name"] == "Giulia B."
    assert response.json()["preferred_currency"] == "USD"
    assert (await client.get("/api/v1/users/me", headers=headers)).json()[
        "preferred_currency"
    ] == "USD"


async def test_update_me_rejects_unknown_fields_and_bad_currency(client: AsyncClient) -> None:
    token = await _access_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    for payload in ({"email": "altro@example.com"}, {"preferred_currency": "eur"}):
        response = await client.patch("/api/v1/users/me", headers=headers, json=payload)
        assert response.status_code == 422

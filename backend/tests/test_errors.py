from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.core.exceptions import AppError
from app.main import create_app


class _Payload(BaseModel):
    amount: int
    password: str


@pytest.fixture
async def error_client() -> AsyncIterator[AsyncClient]:
    app: FastAPI = create_app()

    @app.get("/boom-app-error")
    async def _app_error() -> None:
        raise AppError("SPLIT_SUM_MISMATCH", "Le quote non quadrano.", 409, {"expected": "1.00"})

    @app.get("/boom-unexpected")
    async def _unexpected() -> None:
        raise RuntimeError("dettaglio interno che non deve uscire")

    @app.post("/validate")
    async def _validate(payload: _Payload) -> _Payload:
        return payload

    # raise_app_exceptions=False: Starlette rilancia le eccezioni dopo aver risposto 500
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def test_unknown_route_uses_standard_error_format(error_client: AsyncClient) -> None:
    response = await error_client.get("/non-esiste")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"


async def test_method_not_allowed_uses_standard_error_format(error_client: AsyncClient) -> None:
    response = await error_client.delete("/health/live")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


async def test_app_error_is_serialized_with_code_and_details(error_client: AsyncClient) -> None:
    response = await error_client.get("/boom-app-error")
    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "SPLIT_SUM_MISMATCH",
            "message": "Le quote non quadrano.",
            "details": {"expected": "1.00"},
        }
    }


async def test_unexpected_error_returns_generic_500(error_client: AsyncClient) -> None:
    response = await error_client.get("/boom-unexpected")
    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert "dettaglio interno" not in response.text


async def test_validation_error_does_not_echo_submitted_values(error_client: AsyncClient) -> None:
    response = await error_client.post(
        "/validate", json={"amount": "non-numero", "password": "segretissima"}
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["details"]["fields"][0]["loc"] == ["body", "amount"]
    assert "segretissima" not in response.text

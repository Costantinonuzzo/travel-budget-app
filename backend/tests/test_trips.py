from datetime import date

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, Trip, TripMember
from tests.helpers import create_trip, create_user, join


async def test_trips_require_authentication(client: AsyncClient) -> None:
    assert (await client.get("/api/v1/trips")).status_code == 401
    assert (await client.post("/api/v1/trips", json={"title": "X"})).status_code == 401


async def test_create_trip_makes_creator_admin_with_invite(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    marco = await create_user(client, "Marco", preferred_currency="CHF")

    trip = await create_trip(
        client,
        marco,
        destination="  Lisbona  ",
        start_date="2026-08-10",
        end_date="2026-08-17",
        personal_budget_limit="850.5",
    )

    assert trip["title"] == "Lisbona 2026"
    assert trip["destination"] == "Lisbona"
    assert trip["base_currency"] == "CHF"  # valuta preferita dell'utente
    assert trip["budget_visibility"] == "PRIVATE"
    assert trip["status"] == "PLANNING"
    assert trip["member_count"] == 1
    assert trip["my_role"] == "ADMIN"
    assert trip["my_participation_status"] == "CONFIRMED"
    assert trip["my_personal_budget_limit"] == "850.50"
    assert len(trip["invite"]["invite_code"]) >= 22  # almeno 128 bit
    assert trip["invite"]["invite_expires_at"]

    logs = (await db_session.scalars(select(AuditLog).order_by(AuditLog.id))).all()
    assert [(log.entity_type, log.action) for log in logs] == [
        ("TRIP", "CREATE"),
        ("MEMBER", "CREATE"),
    ]
    assert "personal_budget_limit" not in (logs[1].new_values or {})


async def test_create_trip_minimal_and_explicit_currency(client: AsyncClient) -> None:
    marco = await create_user(client)
    trip = await create_trip(client, marco, base_currency="JPY", destination="")
    assert trip["destination"] is None
    assert trip["start_date"] is None
    assert trip["base_currency"] == "JPY"
    assert trip["my_personal_budget_limit"] is None


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"title": "   "}, "title"),
        ({"title": "x" * 151}, "title"),
        ({"title": "Ok", "start_date": "2026-08-10", "end_date": "2026-08-01"}, "end_date"),
        ({"title": "Ok", "base_currency": "eur"}, "base_currency"),
        ({"title": "Ok", "personal_budget_limit": "-1"}, "personal_budget_limit"),
        ({"title": "Ok", "personal_budget_limit": "10.555"}, "personal_budget_limit"),
        ({"title": "Ok", "budget_visibility": "FRIENDS"}, "budget_visibility"),
        ({"title": "Ok", "invite_code": "scelto-da-me"}, "invite_code"),
    ],
)
async def test_create_trip_validation(
    client: AsyncClient, payload: dict[str, str], field: str
) -> None:
    marco = await create_user(client)
    response = await client.post("/api/v1/trips", json=payload, headers=marco.headers)
    assert response.status_code == 422
    fields = response.json()["error"]["details"]["fields"]
    assert any(item["loc"][-1] == field for item in fields)


async def test_list_trips_shows_only_my_trips(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    first = await create_trip(client, marco, title="Primo")
    await create_trip(client, marco, title="Secondo")
    await create_trip(client, giulia, title="Di Giulia")

    response = await client.get("/api/v1/trips", headers=marco.headers)

    assert response.status_code == 200
    titles = {trip["title"] for trip in response.json()}
    assert titles == {"Primo", "Secondo"}
    assert all("invite" not in trip for trip in response.json())

    await join(client, giulia, first["invite"]["invite_code"])
    giulia_trips = (await client.get("/api/v1/trips", headers=giulia.headers)).json()
    joined = next(trip for trip in giulia_trips if trip["title"] == "Primo")
    assert joined["my_role"] == "EDITOR"
    assert joined["member_count"] == 2


async def test_read_trip_hides_existence_from_non_members(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    luca = await create_user(client, "Luca")
    trip = await create_trip(client, marco)

    own = await client.get(f"/api/v1/trips/{trip['id']}", headers=marco.headers)
    other = await client.get(f"/api/v1/trips/{trip['id']}", headers=luca.headers)
    missing = await client.get(
        "/api/v1/trips/00000000-0000-0000-0000-000000000000", headers=luca.headers
    )

    assert own.status_code == 200
    assert other.status_code == 404
    assert missing.status_code == 404
    assert other.json() == missing.json()  # stessa risposta: nessuna enumerazione


async def test_invite_is_visible_only_to_admins(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco)
    await join(client, giulia, trip["invite"]["invite_code"])

    response = await client.get(f"/api/v1/trips/{trip['id']}", headers=giulia.headers)

    assert response.status_code == 200
    assert response.json()["invite"] is None


async def test_update_trip_changes_fields_and_writes_audit(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    marco = await create_user(client)
    trip = await create_trip(client, marco, start_date="2026-08-10", end_date="2026-08-17")

    response = await client.patch(
        f"/api/v1/trips/{trip['id']}",
        json={"title": "Lisbona e Porto", "destination": None, "budget_visibility": "PUBLIC"},
        headers=marco.headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Lisbona e Porto"
    assert body["budget_visibility"] == "PUBLIC"
    assert body["start_date"] == "2026-08-10"  # campi assenti invariati

    log = await db_session.scalar(
        select(AuditLog).where(AuditLog.action == "UPDATE").order_by(AuditLog.id.desc())
    )
    assert log is not None
    assert log.old_values == {"title": "Lisbona 2026", "budget_visibility": "PRIVATE"}
    assert log.new_values == {"title": "Lisbona e Porto", "budget_visibility": "PUBLIC"}


async def test_update_trip_checks_dates_against_stored_values(client: AsyncClient) -> None:
    marco = await create_user(client)
    trip = await create_trip(client, marco, start_date="2026-08-10", end_date="2026-08-17")

    response = await client.patch(
        f"/api/v1/trips/{trip['id']}", json={"end_date": "2026-08-01"}, headers=marco.headers
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"]["fields"][0]["loc"] == ["body", "end_date"]


async def test_update_trip_rejects_null_title_and_base_currency_change(
    client: AsyncClient,
) -> None:
    marco = await create_user(client)
    trip = await create_trip(client, marco)
    url = f"/api/v1/trips/{trip['id']}"

    assert (await client.patch(url, json={"title": None}, headers=marco.headers)).status_code == 422
    response = await client.patch(url, json={"base_currency": "USD"}, headers=marco.headers)
    assert response.status_code == 422


async def test_update_without_changes_writes_no_audit(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    marco = await create_user(client)
    trip = await create_trip(client, marco)
    before = await db_session.scalar(select(func.count()).select_from(AuditLog))

    response = await client.patch(
        f"/api/v1/trips/{trip['id']}", json={"title": "Lisbona 2026"}, headers=marco.headers
    )

    assert response.status_code == 200
    assert await db_session.scalar(select(func.count()).select_from(AuditLog)) == before


async def test_only_admin_can_edit_or_delete(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco)
    await join(client, giulia, trip["invite"]["invite_code"])
    url = f"/api/v1/trips/{trip['id']}"

    patch = await client.patch(url, json={"title": "Mio"}, headers=giulia.headers)
    delete = await client.delete(url, headers=giulia.headers)

    assert patch.status_code == 403
    assert patch.json()["error"]["code"] == "FORBIDDEN_ROLE"
    assert delete.status_code == 403


async def test_delete_trip_removes_members_and_history(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    marco = await create_user(client)
    trip = await create_trip(client, marco)

    response = await client.delete(f"/api/v1/trips/{trip['id']}", headers=marco.headers)

    assert response.status_code == 204
    assert await db_session.scalar(select(func.count()).select_from(Trip)) == 0
    assert await db_session.scalar(select(func.count()).select_from(TripMember)) == 0
    assert await db_session.scalar(select(func.count()).select_from(AuditLog)) == 0
    after = await client.get(f"/api/v1/trips/{trip['id']}", headers=marco.headers)
    assert after.status_code == 404


async def test_trip_dates_roundtrip_as_iso(client: AsyncClient) -> None:
    marco = await create_user(client)
    trip = await create_trip(client, marco, start_date=str(date(2026, 12, 30)))
    assert trip["start_date"] == "2026-12-30"
    assert trip["end_date"] is None

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import invite_per_ip
from app.models import AuditLog, Trip
from tests.helpers import create_trip, create_user, join


async def _expire(db_session: AsyncSession, trip_id: str) -> None:
    await db_session.execute(
        update(Trip)
        .where(Trip.id == trip_id)
        .values(invite_expires_at=datetime.now(UTC) - timedelta(minutes=1))
    )


async def test_public_preview_shows_trip_without_secrets(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    trip = await create_trip(
        client, marco, destination="Lisbona", start_date="2026-08-10", personal_budget_limit="900"
    )
    code = trip["invite"]["invite_code"]

    response = await client.get(f"/api/v1/invites/{code}")

    assert response.status_code == 200
    assert response.json() == {
        "title": "Lisbona 2026",
        "destination": "Lisbona",
        "start_date": "2026-08-10",
        "end_date": None,
        "base_currency": "EUR",
        "organizer_name": "Marco",
        "member_count": 1,
        "member_trip_id": None,
    }


async def test_preview_tells_members_where_the_trip_is(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco)
    code = trip["invite"]["invite_code"]

    as_member = await client.get(f"/api/v1/invites/{code}", headers=marco.headers)
    as_guest = await client.get(f"/api/v1/invites/{code}", headers=giulia.headers)
    bad_token = await client.get(
        f"/api/v1/invites/{code}", headers={"Authorization": "Bearer non-valido"}
    )

    assert as_member.json()["member_trip_id"] == trip["id"]
    assert as_guest.json()["member_trip_id"] is None
    assert bad_token.status_code == 200  # endpoint pubblico: un token rotto non blocca


async def test_unknown_and_expired_invites(client: AsyncClient, db_session: AsyncSession) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco)
    code = trip["invite"]["invite_code"]

    unknown = await client.get("/api/v1/invites/codice-inventato")
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "RESOURCE_NOT_FOUND"

    await _expire(db_session, trip["id"])
    expired = await client.get(f"/api/v1/invites/{code}")
    expired_join = await client.post(f"/api/v1/invites/{code}/join", headers=giulia.headers)

    assert expired.status_code == 410
    assert expired.json()["error"]["code"] == "INVITE_EXPIRED"
    assert "title" not in expired.text
    assert expired_join.status_code == 410


async def test_join_adds_editor_with_status_and_private_budget(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco)

    joined = await join(
        client,
        giulia,
        trip["invite"]["invite_code"],
        participation_status="MAYBE",
        personal_budget_limit="850.00",
    )

    assert joined["id"] == trip["id"]
    assert joined["my_role"] == "EDITOR"
    assert joined["my_participation_status"] == "MAYBE"
    assert joined["my_personal_budget_limit"] == "850.00"
    assert joined["member_count"] == 2
    assert joined["invite"] is None

    log = await db_session.scalar(select(AuditLog).order_by(AuditLog.id.desc()))
    assert log is not None
    assert (log.entity_type, log.action) == ("MEMBER", "CREATE")
    assert log.new_values == {"role": "EDITOR", "participation_status": "MAYBE"}


async def test_join_without_body_defaults_to_confirmed(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco)

    response = await client.post(
        f"/api/v1/invites/{trip['invite']['invite_code']}/join", headers=giulia.headers
    )

    assert response.status_code == 201
    assert response.json()["my_participation_status"] == "CONFIRMED"


async def test_join_twice_is_a_no_op(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco)
    code = trip["invite"]["invite_code"]
    await join(client, giulia, code, personal_budget_limit="500")

    again = await client.post(
        f"/api/v1/invites/{code}/join",
        json={"participation_status": "MAYBE", "personal_budget_limit": "1"},
        headers=giulia.headers,
    )
    owner_again = await client.post(f"/api/v1/invites/{code}/join", headers=marco.headers)

    assert again.status_code == 200
    assert again.json()["my_participation_status"] == "CONFIRMED"
    assert again.json()["my_personal_budget_limit"] == "500.00"
    assert owner_again.status_code == 200
    assert owner_again.json()["my_role"] == "ADMIN"


async def test_join_requires_authentication_and_valid_body(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    trip = await create_trip(client, marco)
    code = trip["invite"]["invite_code"]

    anonymous = await client.post(f"/api/v1/invites/{code}/join")
    left_status = await client.post(
        f"/api/v1/invites/{code}/join",
        json={"participation_status": "LEFT"},
        headers=marco.headers,
    )

    assert anonymous.status_code == 401
    assert left_status.status_code == 422


async def test_regenerate_invalidates_old_code(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco)
    old_code = trip["invite"]["invite_code"]

    response = await client.post(
        f"/api/v1/trips/{trip['id']}/invite/regenerate",
        json={"expires_in_days": 3},
        headers=marco.headers,
    )

    assert response.status_code == 200
    new = response.json()
    assert new["invite_code"] != old_code
    expires = datetime.fromisoformat(new["invite_expires_at"])
    assert timedelta(days=2, hours=23) < expires - datetime.now(UTC) <= timedelta(days=3)
    assert (await client.get(f"/api/v1/invites/{old_code}")).status_code == 404
    await join(client, giulia, new["invite_code"])

    log = await db_session.scalar(
        select(AuditLog).where(AuditLog.entity_type == "TRIP").order_by(AuditLog.id.desc())
    )
    assert log is not None
    assert log.new_values is not None
    assert log.new_values["invite_regenerated"] is True
    assert new["invite_code"] not in str(log.new_values)  # il codice non va nello storico


async def test_regenerate_revives_expired_invite_with_default_days(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    marco = await create_user(client, "Marco")
    trip = await create_trip(client, marco)
    await _expire(db_session, trip["id"])

    response = await client.post(
        f"/api/v1/trips/{trip['id']}/invite/regenerate", headers=marco.headers
    )

    assert response.status_code == 200
    expires = datetime.fromisoformat(response.json()["invite_expires_at"])
    assert expires - datetime.now(UTC) > timedelta(days=13)
    assert (
        await client.get(f"/api/v1/invites/{response.json()['invite_code']}")
    ).status_code == 200


async def test_regenerate_is_admin_only_and_validates_days(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco)
    await join(client, giulia, trip["invite"]["invite_code"])
    url = f"/api/v1/trips/{trip['id']}/invite/regenerate"

    assert (await client.post(url, headers=giulia.headers)).status_code == 403
    for days in (0, 31):
        response = await client.post(url, json={"expires_in_days": days}, headers=marco.headers)
        assert response.status_code == 422


async def test_invite_lookups_are_rate_limited(client: AsyncClient) -> None:
    for _ in range(invite_per_ip.limit):
        await client.get("/api/v1/invites/tentativo")
    response = await client.get("/api/v1/invites/tentativo")
    assert response.status_code == 429
    assert "retry-after" in response.headers

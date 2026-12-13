from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from tests.helpers import TestUser, create_trip, create_user, join


async def _trip_with_members(
    client: AsyncClient, **trip_fields: str
) -> tuple[dict[str, Any], TestUser, TestUser]:
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    trip = await create_trip(client, marco, personal_budget_limit="900", **trip_fields)
    await join(client, giulia, trip["invite"]["invite_code"], personal_budget_limit="600")
    return trip, marco, giulia


async def test_members_hide_other_budgets_when_private(client: AsyncClient) -> None:
    trip, marco, _giulia = await _trip_with_members(client)

    response = await client.get(f"/api/v1/trips/{trip['id']}/members", headers=marco.headers)

    assert response.status_code == 200
    members = {m["display_name"]: m for m in response.json()}
    assert members["Marco"]["personal_budget_limit"] == "900.00"  # il proprio sì
    assert members["Giulia"]["personal_budget_limit"] is None  # anche per l'admin
    assert members["Marco"]["role"] == "ADMIN"
    assert members["Giulia"]["role"] == "EDITOR"
    assert "email" not in members["Giulia"]


async def test_members_show_budgets_when_public(client: AsyncClient) -> None:
    trip, _marco, giulia = await _trip_with_members(client, budget_visibility="PUBLIC")

    response = await client.get(f"/api/v1/trips/{trip['id']}/members", headers=giulia.headers)

    members = {m["display_name"]: m for m in response.json()}
    assert members["Marco"]["personal_budget_limit"] == "900.00"


async def test_viewer_cannot_list_members_but_can_read_trip(client: AsyncClient) -> None:
    trip, marco, giulia = await _trip_with_members(client)
    await client.patch(
        f"/api/v1/trips/{trip['id']}/members/{giulia.id}",
        json={"role": "VIEWER"},
        headers=marco.headers,
    )

    members = await client.get(f"/api/v1/trips/{trip['id']}/members", headers=giulia.headers)
    detail = await client.get(f"/api/v1/trips/{trip['id']}", headers=giulia.headers)

    assert members.status_code == 403
    assert detail.status_code == 200
    assert detail.json()["my_role"] == "VIEWER"


async def test_update_my_membership(client: AsyncClient, db_session: AsyncSession) -> None:
    trip, _marco, giulia = await _trip_with_members(client)
    url = f"/api/v1/trips/{trip['id']}/members/me"

    response = await client.patch(
        url,
        json={"participation_status": "MAYBE", "personal_budget_limit": "750.25"},
        headers=giulia.headers,
    )

    assert response.status_code == 200
    assert response.json()["participation_status"] == "MAYBE"
    assert response.json()["personal_budget_limit"] == "750.25"

    log = await db_session.scalar(select(AuditLog).order_by(AuditLog.id.desc()))
    assert log is not None
    assert log.new_values == {"participation_status": "MAYBE"}  # il budget non va nello storico

    cleared = await client.patch(url, json={"personal_budget_limit": None}, headers=giulia.headers)
    assert cleared.json()["personal_budget_limit"] is None
    assert cleared.json()["participation_status"] == "MAYBE"


async def test_budget_only_change_writes_no_audit(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trip, _marco, giulia = await _trip_with_members(client)
    last_before = await db_session.scalar(select(AuditLog.id).order_by(AuditLog.id.desc()))

    await client.patch(
        f"/api/v1/trips/{trip['id']}/members/me",
        json={"personal_budget_limit": "100"},
        headers=giulia.headers,
    )

    assert await db_session.scalar(select(AuditLog.id).order_by(AuditLog.id.desc())) == last_before


async def test_member_cannot_set_system_statuses(client: AsyncClient) -> None:
    trip, _marco, giulia = await _trip_with_members(client)
    url = f"/api/v1/trips/{trip['id']}/members/me"
    for status_value in ("LEFT", "WITHDRAWN_OPEN_BALANCE", None):
        response = await client.patch(
            url, json={"participation_status": status_value}, headers=giulia.headers
        )
        assert response.status_code == 422


async def test_admin_changes_roles_but_keeps_one_admin(client: AsyncClient) -> None:
    trip, marco, giulia = await _trip_with_members(client)
    base = f"/api/v1/trips/{trip['id']}/members"

    demote_self = await client.patch(
        f"{base}/{marco.id}", json={"role": "EDITOR"}, headers=marco.headers
    )
    assert demote_self.status_code == 409
    assert demote_self.json()["error"]["code"] == "LAST_ADMIN"

    promote = await client.patch(
        f"{base}/{giulia.id}", json={"role": "ADMIN"}, headers=marco.headers
    )
    assert promote.status_code == 200
    assert promote.json()["role"] == "ADMIN"
    assert promote.json()["personal_budget_limit"] is None  # budget privato anche per l'admin

    demote_now_ok = await client.patch(
        f"{base}/{marco.id}", json={"role": "EDITOR"}, headers=marco.headers
    )
    assert demote_now_ok.status_code == 200

    # Marco non è più admin: non può cambiare ruoli
    forbidden = await client.patch(
        f"{base}/{giulia.id}", json={"role": "VIEWER"}, headers=marco.headers
    )
    assert forbidden.status_code == 403


async def test_change_role_of_unknown_member(client: AsyncClient) -> None:
    trip, marco, _giulia = await _trip_with_members(client)
    luca = await create_user(client, "Luca")

    response = await client.patch(
        f"/api/v1/trips/{trip['id']}/members/{luca.id}",
        json={"role": "EDITOR"},
        headers=marco.headers,
    )

    assert response.status_code == 404


async def test_member_leaves_and_loses_access(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trip, marco, giulia = await _trip_with_members(client)

    response = await client.post(
        f"/api/v1/trips/{trip['id']}/members/me/leave", headers=giulia.headers
    )

    assert response.status_code == 200
    assert response.json() == {"participation_status": "LEFT", "open_balance": "0.00"}
    assert (
        await client.get(f"/api/v1/trips/{trip['id']}", headers=giulia.headers)
    ).status_code == 404
    assert (await client.get("/api/v1/trips", headers=giulia.headers)).json() == []

    members = (
        await client.get(f"/api/v1/trips/{trip['id']}/members", headers=marco.headers)
    ).json()
    assert [m["display_name"] for m in members] == ["Marco"]
    detail = (await client.get(f"/api/v1/trips/{trip['id']}", headers=marco.headers)).json()
    assert detail["member_count"] == 1


async def test_member_can_rejoin_after_leaving(client: AsyncClient) -> None:
    trip, marco, giulia = await _trip_with_members(client)
    await client.patch(
        f"/api/v1/trips/{trip['id']}/members/{giulia.id}",
        json={"role": "ADMIN"},
        headers=marco.headers,
    )
    await client.post(f"/api/v1/trips/{trip['id']}/members/me/leave", headers=giulia.headers)

    rejoined = await join(client, giulia, trip["invite"]["invite_code"])

    assert rejoined["my_role"] == "EDITOR"  # rientra come editor, non come admin
    assert rejoined["my_personal_budget_limit"] is None
    assert rejoined["member_count"] == 2


async def test_last_admin_cannot_leave(client: AsyncClient) -> None:
    trip, marco, _giulia = await _trip_with_members(client)
    solo = await create_trip(client, marco, title="Da solo")

    with_others = await client.post(
        f"/api/v1/trips/{trip['id']}/members/me/leave", headers=marco.headers
    )
    alone = await client.post(f"/api/v1/trips/{solo['id']}/members/me/leave", headers=marco.headers)

    assert with_others.status_code == 409
    assert "nomina un altro admin" in with_others.json()["error"]["message"]
    assert alone.status_code == 409
    assert "elimina il viaggio" in alone.json()["error"]["message"]


async def test_audit_log_lists_history_with_cursor(client: AsyncClient) -> None:
    trip, marco, giulia = await _trip_with_members(client)
    await client.patch(
        f"/api/v1/trips/{trip['id']}", json={"title": "Nuovo"}, headers=marco.headers
    )
    url = f"/api/v1/trips/{trip['id']}/audit-logs"

    first = await client.get(url, params={"limit": 2}, headers=giulia.headers)
    assert first.status_code == 200
    page = first.json()
    assert [item["action"] for item in page["items"]] == ["UPDATE", "CREATE"]
    assert page["items"][0]["actor_name"] == "Marco"
    assert page["items"][0]["new_values"] == {"title": "Nuovo"}
    assert page["next_before"] == page["items"][-1]["id"]

    second = (
        await client.get(
            url, params={"limit": 2, "before": page["next_before"]}, headers=giulia.headers
        )
    ).json()
    assert len(second["items"]) == 2
    assert second["next_before"] is None
    assert all(item["id"] < page["next_before"] for item in second["items"])

    only_trip = (
        await client.get(url, params={"entity_type": "TRIP"}, headers=giulia.headers)
    ).json()
    assert {item["entity_type"] for item in only_trip["items"]} == {"TRIP"}


async def test_audit_log_never_contains_budgets(client: AsyncClient) -> None:
    trip, marco, giulia = await _trip_with_members(client)
    await client.patch(
        f"/api/v1/trips/{trip['id']}/members/me",
        json={"participation_status": "MAYBE", "personal_budget_limit": "123.45"},
        headers=giulia.headers,
    )

    response = await client.get(f"/api/v1/trips/{trip['id']}/audit-logs", headers=marco.headers)

    assert "personal_budget_limit" not in response.text
    assert "123.45" not in response.text
    assert "900" not in response.text

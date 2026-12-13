from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog
from tests.helpers import TestUser, create_trip, create_user, join

DINNER = {
    "title": "Cena da Ramiro",
    "category": "FOOD",
    "pricing_mode": "TOTAL_SHARED",
    "estimated_cost_original": "100",
    "external_url": "https://www.cervejariaramiro.pt/",
    "location_name": "Avenida Almirante Reis",
    "start_datetime": "2026-07-11T20:30:00Z",
    "end_datetime": "2026-07-11T22:30:00Z",
}


async def _setup(
    client: AsyncClient, **trip_fields: Any
) -> tuple[dict[str, Any], TestUser, TestUser, TestUser]:
    """Viaggio dal 10 al 14 luglio: Marco admin, Giulia e Luca editor confermati."""
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    luca = await create_user(client, "Luca")
    fields = {"start_date": "2026-07-10", "end_date": "2026-07-14", **trip_fields}
    trip = await create_trip(client, marco, **fields)
    code = trip["invite"]["invite_code"]
    await join(client, giulia, code)
    await join(client, luca, code)
    return trip, marco, giulia, luca


def _items_url(trip: dict[str, Any], suffix: str = "") -> str:
    return f"/api/v1/trips/{trip['id']}/items{suffix}"


async def _propose(
    client: AsyncClient, trip: dict[str, Any], user: TestUser, **overrides: Any
) -> dict[str, Any]:
    response = await client.post(
        _items_url(trip), json={**DINNER, **overrides}, headers=user.headers
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


async def _set_role(
    client: AsyncClient, trip: dict[str, Any], admin: TestUser, user: TestUser, role: str
) -> None:
    response = await client.patch(
        f"/api/v1/trips/{trip['id']}/members/{user.id}", json={"role": role}, headers=admin.headers
    )
    assert response.status_code == 200, response.text


# ------------------------------------------------------------------ creazione


async def test_create_proposal(client: AsyncClient) -> None:
    trip, _marco, giulia, _luca = await _setup(client)

    item = await _propose(client, trip, giulia)

    assert item["status"] == "PROPOSAL"
    assert item["created_by"] == giulia.id
    assert item["created_by_name"] == "Giulia"
    assert item["estimated_cost_original"] == "100.00"
    assert item["original_currency"] == "EUR"
    assert item["estimated_cost_base"] == "100.00"
    assert item["participants_count"] == 3
    assert item["share_per_person"] == "33.33"
    assert item["my_participation"] is True
    assert item["votes"] == {"approve": 0, "neutral": 0, "oppose": 0}
    assert item["my_vote"] is None
    assert item["external_url"] == "https://www.cervejariaramiro.pt/"


async def test_pricing_mode_is_required(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    payload = {k: v for k, v in DINNER.items() if k != "pricing_mode"}

    response = await client.post(_items_url(trip), json=payload, headers=marco.headers)

    assert response.status_code == 422


async def test_fixed_per_person_share_is_the_price(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)

    item = await _propose(
        client, trip, marco, pricing_mode="FIXED_PER_PERSON", estimated_cost_original="25.5"
    )

    assert item["share_per_person"] == "25.50"


async def test_rejects_non_http_links(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)

    for url in ("javascript:alert(1)", "ftp://example.com/file", "non un link"):
        response = await client.post(
            _items_url(trip), json={**DINNER, "external_url": url}, headers=marco.headers
        )
        assert response.status_code == 422, url


async def test_rejects_end_before_start_and_negative_cost(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)

    wrong_order = await client.post(
        _items_url(trip),
        json={**DINNER, "end_datetime": "2026-07-11T19:00:00Z"},
        headers=marco.headers,
    )
    negative = await client.post(
        _items_url(trip), json={**DINNER, "estimated_cost_original": "-1"}, headers=marco.headers
    )
    naive = await client.post(
        _items_url(trip),
        json={**DINNER, "start_datetime": "2026-07-11T20:30:00", "end_datetime": None},
        headers=marco.headers,
    )

    assert wrong_order.status_code == 422
    assert negative.status_code == 422
    assert naive.status_code == 422  # gli orari devono avere un fuso esplicito


async def test_currency_must_match_trip(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)

    response = await client.post(
        _items_url(trip), json={**DINNER, "original_currency": "USD"}, headers=marco.headers
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"]["fields"][0]["loc"] == ["body", "original_currency"]


async def test_viewer_cannot_propose_and_outsiders_get_404(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    outsider = await create_user(client, "Sara")
    await _set_role(client, trip, marco, giulia, "VIEWER")

    as_viewer = await client.post(_items_url(trip), json=DINNER, headers=giulia.headers)
    as_outsider = await client.get(_items_url(trip), headers=outsider.headers)

    assert as_viewer.status_code == 403
    assert as_outsider.status_code == 404


# -------------------------------------------------------------------- lettura


async def test_list_filters_by_status(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    first = await _propose(client, trip, marco, title="Tram 28")
    await _propose(client, trip, marco, title="Oceanario")
    await client.post(_items_url(trip, f"/{first['id']}/confirm"), headers=marco.headers)

    proposals = await client.get(
        _items_url(trip), params={"status": "PROPOSAL"}, headers=marco.headers
    )
    itinerary = await client.get(
        _items_url(trip), params={"status": "CONFIRMED,NEEDS_RESCHEDULE"}, headers=marco.headers
    )
    everything = await client.get(_items_url(trip), headers=marco.headers)
    invalid = await client.get(
        _items_url(trip), params={"status": "ARCHIVED"}, headers=marco.headers
    )

    assert [i["title"] for i in proposals.json()] == ["Oceanario"]
    assert [i["title"] for i in itinerary.json()] == ["Tram 28"]
    assert len(everything.json()) == 2
    assert invalid.status_code == 422


async def test_viewer_sees_only_itinerary_without_money(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    confirmed = await _propose(client, trip, marco, title="Tram 28")
    await _propose(client, trip, marco, title="Oceanario")
    await client.post(_items_url(trip, f"/{confirmed['id']}/confirm"), headers=marco.headers)
    await _set_role(client, trip, marco, giulia, "VIEWER")

    response = await client.get(_items_url(trip), headers=giulia.headers)
    only_proposals = await client.get(
        _items_url(trip), params={"status": "PROPOSAL"}, headers=giulia.headers
    )

    assert response.status_code == 200
    [item] = response.json()
    assert item["title"] == "Tram 28"
    for field in (
        "estimated_cost_original",
        "original_currency",
        "estimated_cost_base",
        "share_per_person",
        "participants_count",
        "my_participation",
        "votes",
        "my_vote",
    ):
        assert item[field] is None, field
    assert only_proposals.json() == []


# ----------------------------------------------------------------------- voti


async def test_votes_are_upserted_and_counted(client: AsyncClient) -> None:
    trip, marco, giulia, luca = await _setup(client)
    item = await _propose(client, trip, marco)
    vote_url = _items_url(trip, f"/{item['id']}/vote")

    await client.put(vote_url, json={"vote": "APPROVE"}, headers=marco.headers)
    await client.put(vote_url, json={"vote": "OPPOSE"}, headers=giulia.headers)
    await client.put(vote_url, json={"vote": "APPROVE"}, headers=giulia.headers)  # ci ripensa
    response = await client.put(vote_url, json={"vote": "NEUTRAL"}, headers=luca.headers)

    assert response.status_code == 200
    assert response.json()["votes"] == {"approve": 2, "neutral": 1, "oppose": 0}
    assert response.json()["my_vote"] == "NEUTRAL"
    listed = await client.get(_items_url(trip), headers=giulia.headers)
    assert listed.json()[0]["my_vote"] == "APPROVE"


async def test_invalid_vote_value(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    item = await _propose(client, trip, marco)

    response = await client.put(
        _items_url(trip, f"/{item['id']}/vote"), json={"vote": "MAYBE"}, headers=marco.headers
    )

    assert response.status_code == 422


async def test_cannot_vote_confirmed_item(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _propose(client, trip, marco)
    await client.post(_items_url(trip, f"/{item['id']}/confirm"), headers=marco.headers)

    response = await client.put(
        _items_url(trip, f"/{item['id']}/vote"), json={"vote": "APPROVE"}, headers=giulia.headers
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ITEM_NOT_VOTABLE"


# ------------------------------------------------------------------- conferma


async def test_only_admin_confirms_and_it_is_audited(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _propose(client, trip, giulia)
    url = _items_url(trip, f"/{item['id']}/confirm")

    by_editor = await client.post(url, headers=giulia.headers)
    by_admin = await client.post(url, headers=marco.headers)
    again = await client.post(url, headers=marco.headers)

    assert by_editor.status_code == 403
    assert by_admin.status_code == 200
    assert by_admin.json()["status"] == "CONFIRMED"
    assert again.status_code == 200  # idempotente
    logs = (await db_session.scalars(select(AuditLog).where(AuditLog.entity_type == "ITEM"))).all()
    assert len(logs) == 1
    assert logs[0].old_values == {"status": "PROPOSAL"}
    assert logs[0].new_values == {"status": "CONFIRMED", "title": "Cena da Ramiro"}


async def test_cannot_confirm_outside_trip_dates(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    late = await _propose(
        client,
        trip,
        marco,
        start_datetime="2026-07-14T21:00:00Z",
        end_datetime="2026-07-15T01:00:00Z",
    )
    undated = await _propose(client, trip, marco, start_datetime=None, end_datetime=None)

    late_response = await client.post(
        _items_url(trip, f"/{late['id']}/confirm"), headers=marco.headers
    )
    undated_response = await client.post(
        _items_url(trip, f"/{undated['id']}/confirm"), headers=marco.headers
    )

    assert late_response.status_code == 409
    assert late_response.json()["error"]["code"] == "ITEM_OUTSIDE_TRIP_DATES"
    assert undated_response.status_code == 200  # senza orario resta nell'itinerario "senza data"


# ------------------------------------------------------- modifica ed eliminazione


async def test_any_participant_edits_proposals(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _propose(client, trip, marco)

    response = await client.patch(
        _items_url(trip, f"/{item['id']}"),
        json={"estimated_cost_original": "120", "location_name": "  "},
        headers=giulia.headers,
    )

    assert response.status_code == 200
    assert response.json()["estimated_cost_original"] == "120.00"
    assert response.json()["share_per_person"] == "40.00"
    assert response.json()["location_name"] is None


async def test_patch_validations(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    item = await _propose(client, trip, marco)
    url = _items_url(trip, f"/{item['id']}")

    null_title = await client.patch(url, json={"title": None}, headers=marco.headers)
    end_before_saved_start = await client.patch(
        url, json={"end_datetime": "2026-07-11T08:00:00Z"}, headers=marco.headers
    )
    unknown_field = await client.patch(url, json={"status": "CONFIRMED"}, headers=marco.headers)

    assert null_title.status_code == 422
    assert end_before_saved_start.status_code == 422
    assert unknown_field.status_code == 422  # lo stato cambia solo con /confirm


async def test_confirmed_items_are_edited_only_by_admin_with_audit(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _propose(client, trip, marco)
    await client.post(_items_url(trip, f"/{item['id']}/confirm"), headers=marco.headers)
    url = _items_url(trip, f"/{item['id']}")

    by_editor = await client.patch(url, json={"title": "Cena"}, headers=giulia.headers)
    by_admin = await client.patch(
        url, json={"estimated_cost_original": "90", "image_url": None}, headers=marco.headers
    )

    assert by_editor.status_code == 403
    assert by_admin.status_code == 200
    logs = (
        await db_session.scalars(
            select(AuditLog).where(AuditLog.entity_type == "ITEM").order_by(AuditLog.id)
        )
    ).all()
    assert logs[-1].old_values == {"estimated_cost_original": "100.00"}
    assert logs[-1].new_values == {"estimated_cost_original": "90.00"}


async def test_delete_rules(client: AsyncClient, db_session: AsyncSession) -> None:
    trip, marco, giulia, luca = await _setup(client)
    giulias = await _propose(client, trip, giulia, title="Fado")
    lucas = await _propose(client, trip, luca, title="Sintra")
    confirmed = await _propose(client, trip, giulia, title="Belém")
    await client.put(
        _items_url(trip, f"/{giulias['id']}/vote"), json={"vote": "APPROVE"}, headers=luca.headers
    )
    await client.post(_items_url(trip, f"/{confirmed['id']}/confirm"), headers=marco.headers)

    other_proposal = await client.delete(
        _items_url(trip, f"/{lucas['id']}"), headers=giulia.headers
    )
    own_proposal = await client.delete(
        _items_url(trip, f"/{giulias['id']}"), headers=giulia.headers
    )
    own_confirmed = await client.delete(
        _items_url(trip, f"/{confirmed['id']}"), headers=giulia.headers
    )
    admin_confirmed = await client.delete(
        _items_url(trip, f"/{confirmed['id']}"), headers=marco.headers
    )
    missing = await client.delete(_items_url(trip, f"/{giulias['id']}"), headers=marco.headers)

    assert other_proposal.status_code == 403
    assert own_proposal.status_code == 204  # voti eliminati a cascata
    assert own_confirmed.status_code == 403
    assert admin_confirmed.status_code == 204
    assert missing.status_code == 404
    deletes = (await db_session.scalars(select(AuditLog).where(AuditLog.action == "DELETE"))).all()
    assert [log.old_values["title"] for log in deletes if log.old_values] == ["Belém"]


async def test_items_of_other_trips_are_not_found(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    other_trip = await create_trip(client, marco, title="Porto")
    item = await _propose(client, trip, marco)

    response = await client.patch(
        f"/api/v1/trips/{other_trip['id']}/items/{item['id']}",
        json={"title": "Cena"},
        headers=marco.headers,
    )

    assert response.status_code == 404


# ---------------------------------------------------------------- partecipazione


async def test_opting_out_changes_the_share(client: AsyncClient) -> None:
    trip, marco, giulia, luca = await _setup(client)
    item = await _propose(client, trip, marco, estimated_cost_original="90")
    url = _items_url(trip, f"/{item['id']}/participation")

    response = await client.put(url, json={"is_participating": False}, headers=luca.headers)
    seen_by_marco = await client.get(_items_url(trip), headers=marco.headers)

    assert response.status_code == 200
    assert response.json()["my_participation"] is False
    assert response.json()["participants_count"] == 2
    assert response.json()["share_per_person"] == "45.00"
    assert seen_by_marco.json()[0]["my_participation"] is True

    back = await client.put(url, json={"is_participating": True}, headers=luca.headers)
    assert back.json()["share_per_person"] == "30.00"

    for user in (marco, giulia, luca):
        await client.put(url, json={"is_participating": False}, headers=user.headers)
    nobody = await client.get(_items_url(trip), headers=marco.headers)
    assert nobody.json()[0]["participants_count"] == 0
    assert nobody.json()[0]["share_per_person"] is None


async def test_share_counts_only_confirmed_travellers(client: AsyncClient) -> None:
    trip, marco, giulia, luca = await _setup(client)
    sara = await create_user(client, "Sara")
    await join(client, sara, trip["invite"]["invite_code"])
    await client.patch(
        f"/api/v1/trips/{trip['id']}/members/me",
        json={"participation_status": "MAYBE"},
        headers=giulia.headers,
    )
    await _set_role(client, trip, marco, luca, "VIEWER")  # segue il viaggio da casa

    item = await _propose(client, trip, marco, estimated_cost_original="100")

    assert item["participants_count"] == 2  # Marco e Sara
    assert item["share_per_person"] == "50.00"


# --------------------------------------------------------- cambio date del viaggio


async def test_changing_trip_dates_flags_items_to_reschedule(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    early = await _propose(
        client,
        trip,
        marco,
        title="Arrivo",
        start_datetime="2026-07-10T10:00:00Z",
        end_datetime=None,
    )
    late = await _propose(
        client, trip, marco, title="Fado", start_datetime="2026-07-13T21:00:00Z", end_datetime=None
    )
    undated = await _propose(
        client, trip, marco, title="Souvenir", start_datetime=None, end_datetime=None
    )
    proposal = await _propose(
        client,
        trip,
        marco,
        title="Sintra",
        start_datetime="2026-07-10T09:00:00Z",
        end_datetime=None,
    )
    for item in (early, late, undated):
        await client.post(_items_url(trip, f"/{item['id']}/confirm"), headers=marco.headers)

    response = await client.patch(
        f"/api/v1/trips/{trip['id']}", json={"start_date": "2026-07-11"}, headers=marco.headers
    )

    assert response.status_code == 200
    items = {
        i["title"]: i for i in (await client.get(_items_url(trip), headers=giulia.headers)).json()
    }
    assert items["Arrivo"]["status"] == "NEEDS_RESCHEDULE"
    assert items["Fado"]["status"] == "CONFIRMED"
    assert items["Souvenir"]["status"] == "CONFIRMED"
    assert items["Sintra"]["status"] == "PROPOSAL"  # le proposte restano in lavagna
    assert proposal["id"]
    log = await db_session.scalar(
        select(AuditLog)
        .where(AuditLog.entity_type == "ITEM", AuditLog.entity_id == early["id"])
        .order_by(AuditLog.id.desc())
        .limit(1)
    )
    assert log is not None
    assert log.new_values == {"status": "NEEDS_RESCHEDULE", "title": "Arrivo"}

    # Spostata dentro le date, l'admin la riconferma
    moved = await client.patch(
        _items_url(trip, f"/{early['id']}"),
        json={"start_datetime": "2026-07-11T10:00:00Z"},
        headers=marco.headers,
    )
    assert moved.json()["status"] == "NEEDS_RESCHEDULE"
    reconfirmed = await client.post(
        _items_url(trip, f"/{early['id']}/confirm"), headers=marco.headers
    )
    assert reconfirmed.json()["status"] == "CONFIRMED"


async def test_deleting_trip_removes_items(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _propose(client, trip, giulia)
    await client.put(
        _items_url(trip, f"/{item['id']}/vote"), json={"vote": "APPROVE"}, headers=marco.headers
    )

    response = await client.delete(f"/api/v1/trips/{trip['id']}", headers=marco.headers)

    assert response.status_code == 204

from typing import Any

from httpx import AsyncClient

from tests.helpers import TestUser, create_trip, create_user, join


async def _setup(
    client: AsyncClient, *, marco_budget: str | None = "1000", **trip_fields: Any
) -> tuple[dict[str, Any], TestUser, TestUser, TestUser]:
    """Marco admin, Giulia confermata (budget 500), Luca "in forse" senza budget."""
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    luca = await create_user(client, "Luca")
    fields: dict[str, Any] = {"start_date": "2026-08-10", "end_date": "2026-08-14", **trip_fields}
    if marco_budget is not None:
        fields["personal_budget_limit"] = marco_budget
    trip = await create_trip(client, marco, **fields)
    code = trip["invite"]["invite_code"]
    await join(client, giulia, code, personal_budget_limit="500")
    await join(client, luca, code, participation_status="MAYBE")
    return trip, marco, giulia, luca


async def _confirmed_item(
    client: AsyncClient, trip: dict[str, Any], admin: TestUser, **fields: Any
) -> dict[str, Any]:
    payload = {"title": "Appartamento", "category": "ACCOMMODATION", "pricing_mode": "TOTAL_SHARED"}
    created = await client.post(
        f"/api/v1/trips/{trip['id']}/items", json={**payload, **fields}, headers=admin.headers
    )
    assert created.status_code == 201, created.text
    item = created.json()
    confirmed = await client.post(
        f"/api/v1/trips/{trip['id']}/items/{item['id']}/confirm", headers=admin.headers
    )
    assert confirmed.status_code == 200
    return dict(item)


async def _proposal(
    client: AsyncClient, trip: dict[str, Any], user: TestUser, **fields: Any
) -> dict[str, Any]:
    payload = {"title": "Escursione", "category": "ACTIVITY", "pricing_mode": "FIXED_PER_PERSON"}
    created = await client.post(
        f"/api/v1/trips/{trip['id']}/items", json={**payload, **fields}, headers=user.headers
    )
    assert created.status_code == 201, created.text
    return dict(created.json())


async def _summary(
    client: AsyncClient, trip: dict[str, Any], user: TestUser, scope: str | None = None
) -> dict[str, Any]:
    response = await client.get(
        f"/api/v1/trips/{trip['id']}/budget/summary",
        params={"scope": scope} if scope else None,
        headers=user.headers,
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


async def test_empty_trip_is_green(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)

    body = await _summary(client, trip, marco)

    assert body["scope"] == "CONFIRMED"
    assert body["base_currency"] == "EUR"
    assert body["active_participants_count"] == 2
    assert body["confirmed_count"] == 2
    assert body["maybe_count"] == 1
    assert body["personal"] == {
        "budget_limit": "1000.00",
        "spent": "0.00",
        "planned": "0.00",
        "remaining": "1000.00",
        "utilization_pct": 0.0,
        "by_category": {
            c: {"spent": "0.00", "planned": "0.00"}
            for c in ("TRANSPORT", "ACCOMMODATION", "ACTIVITY", "FOOD", "OTHER")
        },
    }
    assert body["group_semaphore"] == {
        "status": "GREEN",
        "message": "In budget per tutti",
        "members_in_scope": 2,
        "members_with_budget": 2,
        "common_threshold_visible": False,
        "common_threshold": None,
    }


async def test_planned_counts_only_confirmed_itinerary(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    await _confirmed_item(client, trip, marco, estimated_cost_original="600")
    await _confirmed_item(
        client,
        trip,
        marco,
        title="Cena",
        category="FOOD",
        pricing_mode="FIXED_PER_PERSON",
        estimated_cost_original="35",
    )
    await _proposal(client, trip, giulia, estimated_cost_original="999")  # solo in lavagna

    body = await _summary(client, trip, giulia)

    personal = body["personal"]
    assert personal["planned"] == "335.00"  # 600 / 2 + 35
    assert personal["remaining"] == "165.00"
    assert personal["utilization_pct"] == 67.0
    assert personal["by_category"]["ACCOMMODATION"]["planned"] == "300.00"
    assert personal["by_category"]["FOOD"]["planned"] == "35.00"
    assert personal["by_category"]["ACTIVITY"]["planned"] == "0.00"
    assert body["group_semaphore"]["status"] == "GREEN"


async def test_semaphore_reflects_the_worst_case(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _confirmed_item(client, trip, marco, estimated_cost_original="850")

    yellow = await _summary(client, trip, marco)  # Giulia: 425 su 500 = 85%
    await client.patch(
        f"/api/v1/trips/{trip['id']}/items/{item['id']}",
        json={"estimated_cost_original": "1100"},
        headers=marco.headers,
    )
    red = await _summary(client, trip, marco)  # Giulia: 550 su 500

    assert yellow["personal"]["utilization_pct"] == 42.5  # Marco sta bene
    assert yellow["group_semaphore"]["status"] == "YELLOW"
    assert yellow["group_semaphore"]["message"] == "Vicino al limite per almeno un partecipante"
    assert red["group_semaphore"]["status"] == "RED"
    giulia_view = await _summary(client, trip, giulia)
    assert giulia_view["personal"]["remaining"] == "-50.00"


async def test_eighty_percent_is_still_green(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    await _confirmed_item(client, trip, marco, estimated_cost_original="800")  # Giulia: 400/500

    body = await _summary(client, trip, marco)

    assert body["group_semaphore"]["status"] == "GREEN"


async def test_scope_all_includes_maybe_members(client: AsyncClient) -> None:
    trip, marco, giulia, luca = await _setup(client)
    await _confirmed_item(client, trip, marco, estimated_cost_original="900")

    confirmed = await _summary(client, trip, giulia)
    everyone = await _summary(client, trip, giulia, scope="ALL")
    luca_view = await _summary(client, trip, luca)

    assert confirmed["personal"]["planned"] == "450.00"
    assert everyone["scope"] == "ALL"
    assert everyone["active_participants_count"] == 3
    assert everyone["personal"]["planned"] == "300.00"
    # Luca non ha budget: resta fuori dal semaforo, che lo dice
    assert everyone["group_semaphore"]["members_in_scope"] == 3
    assert everyone["group_semaphore"]["members_with_budget"] == 2
    # Chi è in forse vede quanto spenderebbe venendo
    assert luca_view["personal"]["planned"] == "300.00"
    assert luca_view["personal"]["budget_limit"] is None
    assert luca_view["personal"]["remaining"] is None
    assert luca_view["personal"]["utilization_pct"] is None


async def test_opt_out_moves_the_cost(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _confirmed_item(client, trip, marco, estimated_cost_original="600")
    await client.put(
        f"/api/v1/trips/{trip['id']}/items/{item['id']}/participation",
        json={"is_participating": False},
        headers=giulia.headers,
    )

    giulia_view = await _summary(client, trip, giulia)
    marco_view = await _summary(client, trip, marco)

    assert giulia_view["personal"]["planned"] == "0.00"
    assert marco_view["personal"]["planned"] == "600.00"


async def test_needs_reschedule_items_still_count(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    await _confirmed_item(
        client, trip, marco, estimated_cost_original="200", start_datetime="2026-08-14T10:00:00Z"
    )
    await client.patch(
        f"/api/v1/trips/{trip['id']}", json={"end_date": "2026-08-13"}, headers=marco.headers
    )

    body = await _summary(client, trip, giulia)

    assert body["personal"]["planned"] == "100.00"


async def test_no_budget_anywhere(client: AsyncClient) -> None:
    marco = await create_user(client, "Marco")
    trip = await create_trip(client, marco)

    body = await _summary(client, trip, marco)

    assert body["group_semaphore"]["status"] == "NO_DATA"
    assert body["group_semaphore"]["members_with_budget"] == 0


async def test_zero_budget_with_costs_is_red(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client, marco_budget="0")
    await _confirmed_item(client, trip, marco, estimated_cost_original="10")

    body = await _summary(client, trip, marco)

    assert body["personal"]["utilization_pct"] is None
    assert body["personal"]["remaining"] == "-5.00"
    assert body["group_semaphore"]["status"] == "RED"


async def test_common_threshold_only_with_public_budgets(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    private = await _summary(client, trip, giulia)
    await client.patch(
        f"/api/v1/trips/{trip['id']}", json={"budget_visibility": "PUBLIC"}, headers=marco.headers
    )
    public = await _summary(client, trip, giulia)

    assert private["group_semaphore"]["common_threshold"] is None
    assert public["group_semaphore"]["common_threshold_visible"] is True
    assert public["group_semaphore"]["common_threshold"] == "500.00"


async def test_viewers_are_neither_travellers_nor_allowed(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    await client.patch(
        f"/api/v1/trips/{trip['id']}/members/{giulia.id}",
        json={"role": "VIEWER"},
        headers=marco.headers,
    )
    await _confirmed_item(client, trip, marco, estimated_cost_original="600")

    as_viewer = await client.get(
        f"/api/v1/trips/{trip['id']}/budget/summary", headers=giulia.headers
    )
    body = await _summary(client, trip, marco)

    assert as_viewer.status_code == 403
    assert body["personal"]["planned"] == "600.00"
    assert body["group_semaphore"]["members_in_scope"] == 1


async def test_invalid_scope(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)

    response = await client.get(
        f"/api/v1/trips/{trip['id']}/budget/summary",
        params={"scope": "TUTTI"},
        headers=marco.headers,
    )

    assert response.status_code == 422


async def test_simulate_shows_the_impact_of_a_proposal(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    await _confirmed_item(client, trip, marco, estimated_cost_original="600")  # Giulia: 300
    proposal = await _proposal(client, trip, giulia, estimated_cost_original="250")

    response = await client.post(
        f"/api/v1/trips/{trip['id']}/budget/simulate",
        json={"item_id": proposal["id"]},
        headers=marco.headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["my_share"] == "250.00"
    assert body["current"]["personal"]["planned"] == "300.00"
    assert body["simulated"]["personal"]["planned"] == "550.00"
    assert body["current"]["group_semaphore"]["status"] == "GREEN"
    assert body["simulated"]["group_semaphore"]["status"] == "RED"  # Giulia a 550 su 500
    # La simulazione non cambia nulla
    after = await _summary(client, trip, marco)
    assert after["personal"]["planned"] == "300.00"


async def test_simulate_confirmed_item_changes_nothing(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    item = await _confirmed_item(client, trip, marco, estimated_cost_original="600")

    response = await client.post(
        f"/api/v1/trips/{trip['id']}/budget/simulate",
        json={"item_id": item["id"]},
        headers=marco.headers,
    )

    body = response.json()
    assert body["my_share"] == "300.00"
    assert body["simulated"] == body["current"]


async def test_simulate_unknown_item(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    other = await create_trip(client, marco, title="Porto")
    item = await _proposal(client, other, marco)

    response = await client.post(
        f"/api/v1/trips/{trip['id']}/budget/simulate",
        json={"item_id": item["id"]},
        headers=marco.headers,
    )

    assert response.status_code == 404

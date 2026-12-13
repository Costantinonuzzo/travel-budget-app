from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from httpx import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, TripMember
from tests.helpers import TestUser, create_trip, create_user, join


async def _setup(
    client: AsyncClient,
) -> tuple[dict[str, Any], TestUser, TestUser, TestUser]:
    """Marco admin, Giulia confermata, Luca "in forse" (entrati in quest'ordine)."""
    marco = await create_user(client, "Marco")
    giulia = await create_user(client, "Giulia")
    luca = await create_user(client, "Luca")
    trip = await create_trip(client, marco, personal_budget_limit="1000")
    code = trip["invite"]["invite_code"]
    await join(client, giulia, code, personal_budget_limit="500")
    await join(client, luca, code, participation_status="MAYBE")
    return trip, marco, giulia, luca


async def _fix_join_order(db: AsyncSession, trip: dict[str, Any], *users: TestUser) -> None:
    # Nei test tutto gira in una transazione e now() non cambia: fissiamo l'ordine di ingresso
    start = datetime(2026, 7, 1, tzinfo=UTC)
    for minutes, user in enumerate(users):
        await db.execute(
            update(TripMember)
            .where(TripMember.trip_id == trip["id"], TripMember.user_id == user.id)
            .values(joined_at=start + timedelta(minutes=minutes))
        )


def _url(trip: dict[str, Any], suffix: str = "") -> str:
    return f"/api/v1/trips/{trip['id']}/expenses{suffix}"


async def _post(
    client: AsyncClient,
    trip: dict[str, Any],
    user: TestUser,
    *,
    key: str | None = None,
    **fields: Any,
) -> Response:
    payload = {
        "description": "Cena al Time Out Market",
        "category": "FOOD",
        "expense_date": "2026-08-11T12:00:00Z",
        "amount_original": "100.00",
        "split_mode": "EQUAL",
        **fields,
    }
    headers = {**user.headers, **({"Idempotency-Key": key} if key else {})}
    return await client.post(_url(trip), json=payload, headers=headers)


async def _create(
    client: AsyncClient, trip: dict[str, Any], user: TestUser, **fields: Any
) -> dict[str, Any]:
    response = await _post(client, trip, user, **fields)
    assert response.status_code == 201, response.text
    return dict(response.json())


def _owed(expense: dict[str, Any]) -> dict[str, str]:
    return {split["display_name"]: split["amount_owed_base"] for split in expense["splits"]}


async def _confirmed_item(
    client: AsyncClient, trip: dict[str, Any], admin: TestUser, **fields: Any
) -> dict[str, Any]:
    payload = {
        "title": "Appartamento Alfama",
        "category": "ACCOMMODATION",
        "pricing_mode": "TOTAL_SHARED",
        **fields,
    }
    created = await client.post(
        f"/api/v1/trips/{trip['id']}/items", json=payload, headers=admin.headers
    )
    assert created.status_code == 201, created.text
    item = created.json()
    confirmed = await client.post(
        f"/api/v1/trips/{trip['id']}/items/{item['id']}/confirm", headers=admin.headers
    )
    assert confirmed.status_code == 200
    return dict(item)


async def _summary(client: AsyncClient, trip: dict[str, Any], user: TestUser) -> dict[str, Any]:
    response = await client.get(f"/api/v1/trips/{trip['id']}/budget/summary", headers=user.headers)
    assert response.status_code == 200, response.text
    return dict(response.json())


# ------------------------------------------------------------------ creazione


async def test_equal_split_between_confirmed_travellers(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)

    expense = await _create(client, trip, marco)

    assert expense["amount_base"] == "100.00"
    assert expense["currency_original"] == "EUR"
    assert expense["exchange_rate_frozen"] == "1.000000"
    assert expense["split_mode"] == "EQUAL"
    # Luca è "in forse": la divisione tra tutti riguarda solo i confermati
    assert _owed(expense) == {"Giulia": "50.00", "Marco": "50.00"}
    assert expense["payers"] == [
        {"user_id": marco.id, "display_name": "Marco", "amount_paid_base": "100.00"}
    ]
    assert expense["my_share"] == "50.00"
    assert expense["created_by_name"] == "Marco"

    seen_by_giulia = await client.get(_url(trip, f"/{expense['id']}"), headers=giulia.headers)
    assert seen_by_giulia.status_code == 200
    assert seen_by_giulia.json()["my_share"] == "50.00"


async def test_penny_goes_to_whoever_received_fewer(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trip, marco, giulia, luca = await _setup(client)
    everyone = [marco.id, giulia.id, luca.id]
    await _fix_join_order(db_session, trip, marco, giulia, luca)

    first = await _create(
        client, trip, marco, amount_original="10.00", split_mode="SELECTIVE", participants=everyone
    )
    second = await _create(
        client, trip, marco, amount_original="10.00", split_mode="SELECTIVE", participants=everyone
    )
    third = await _create(
        client, trip, luca, amount_original="10.00", split_mode="SELECTIVE", participants=everyone
    )

    # A parità di centesimi ricevuti vince chi è entrato prima, poi si va a rotazione
    assert _owed(first) == {"Giulia": "3.33", "Luca": "3.33", "Marco": "3.34"}
    assert _owed(second) == {"Giulia": "3.34", "Luca": "3.33", "Marco": "3.33"}
    assert _owed(third) == {"Giulia": "3.33", "Luca": "3.34", "Marco": "3.33"}
    counts = {
        str(user_id): count
        for user_id, count in await db_session.execute(
            select(TripMember.user_id, TripMember.penny_allocation_count).where(
                TripMember.trip_id == trip["id"]
            )
        )
    }
    assert counts == {marco.id: 1, giulia.id: 1, luca.id: 1}


async def test_percentage_split_with_rounding(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trip, marco, giulia, luca = await _setup(client)
    await _fix_join_order(db_session, trip, marco, giulia, luca)

    expense = await _create(
        client,
        trip,
        marco,
        amount_original="0.10",
        split_mode="PERCENTAGE",
        splits=[
            {"user_id": marco.id, "share_value": "33.33"},
            {"user_id": giulia.id, "share_value": "33.33"},
            {"user_id": luca.id, "share_value": "33.34"},
        ],
    )

    assert _owed(expense) == {"Giulia": "0.03", "Luca": "0.03", "Marco": "0.04"}
    assert {split["display_name"]: split["share_value"] for split in expense["splits"]} == {
        "Giulia": "33.33",
        "Luca": "33.34",
        "Marco": "33.33",
    }


async def test_percentages_must_sum_to_100(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)

    response = await _post(
        client,
        trip,
        marco,
        split_mode="PERCENTAGE",
        splits=[
            {"user_id": marco.id, "share_value": "60.00"},
            {"user_id": giulia.id, "share_value": "30.00"},
        ],
    )

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "SPLIT_SUM_MISMATCH"
    assert error["details"] == {"expected": "100.00", "actual": "90.00"}


async def test_exact_split_must_match_total(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    splits = [
        {"user_id": marco.id, "amount_owed_base": "70.00"},
        {"user_id": giulia.id, "amount_owed_base": "28.00"},
    ]

    wrong = await _post(client, trip, marco, split_mode="EXACT", splits=splits)
    splits[1]["amount_owed_base"] = "30.00"
    right = await _post(client, trip, marco, split_mode="EXACT", splits=splits)

    assert wrong.status_code == 409
    assert wrong.json()["error"]["code"] == "SPLIT_SUM_MISMATCH"
    assert wrong.json()["error"]["details"] == {"expected": "100.00", "actual": "98.00"}
    assert right.status_code == 201
    assert _owed(right.json()) == {"Giulia": "30.00", "Marco": "70.00"}


async def test_several_payers_must_cover_the_total(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)

    wrong = await _post(
        client,
        trip,
        marco,
        payers=[
            {"user_id": marco.id, "amount_paid_base": "60.00"},
            {"user_id": giulia.id, "amount_paid_base": "30.00"},
        ],
    )
    right = await _post(
        client,
        trip,
        giulia,
        payers=[
            {"user_id": marco.id, "amount_paid_base": "60.00"},
            {"user_id": giulia.id, "amount_paid_base": "40.00"},
        ],
    )

    assert wrong.status_code == 409
    assert wrong.json()["error"]["code"] == "PAYERS_SUM_MISMATCH"
    assert wrong.json()["error"]["details"] == {"expected": "100.00", "actual": "90.00"}
    assert right.status_code == 201
    assert {p["display_name"]: p["amount_paid_base"] for p in right.json()["payers"]} == {
        "Giulia": "40.00",
        "Marco": "60.00",
    }


async def test_split_payload_must_fit_the_mode(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)

    cases: list[dict[str, Any]] = [
        {"split_mode": "EQUAL", "participants": [marco.id]},
        {"split_mode": "SELECTIVE"},
        {"split_mode": "SELECTIVE", "participants": [marco.id, marco.id]},
        {"split_mode": "PERCENTAGE", "splits": [{"user_id": marco.id, "amount_owed_base": "1"}]},
        {"split_mode": "EXACT", "participants": [giulia.id]},
        {"amount_original": "0"},
        {"currency_original": "USD"},
    ]
    for fields in cases:
        response = await _post(client, trip, marco, **fields)
        assert response.status_code == 422, (fields, response.text)


async def test_only_active_travellers_can_be_in_an_expense(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    stranger = await create_user(client, "Sara")
    await client.patch(
        f"/api/v1/trips/{trip['id']}/members/{giulia.id}",
        json={"role": "VIEWER"},
        headers=marco.headers,
    )

    with_viewer = await _post(
        client, trip, marco, split_mode="SELECTIVE", participants=[marco.id, giulia.id]
    )
    with_stranger = await _post(
        client,
        trip,
        marco,
        payers=[{"user_id": stranger.id, "amount_paid_base": "100.00"}],
    )
    viewer_reads = await client.get(_url(trip), headers=giulia.headers)

    assert with_viewer.status_code == 422
    assert with_viewer.json()["error"]["details"]["fields"][0]["loc"] == ["body", "participants"]
    assert with_stranger.status_code == 422
    assert viewer_reads.status_code == 403


async def test_linked_item_must_belong_to_the_trip(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    other_trip = await create_trip(client, marco, title="Porto")
    other_item = await _confirmed_item(client, other_trip, marco, estimated_cost_original="10")

    response = await _post(client, trip, marco, linked_item_id=other_item["id"])

    assert response.status_code == 422
    assert response.json()["error"]["details"]["fields"][0]["loc"] == ["body", "linked_item_id"]


# ----------------------------------------------------------------- idempotenza


async def test_same_idempotency_key_returns_the_first_response(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    key = str(uuid4())

    first = await _post(client, trip, marco, key=key)
    retry = await _post(client, trip, marco, key=key)
    other_user = await _post(client, trip, giulia, key=key)

    assert first.status_code == retry.status_code == 201
    assert retry.json() == first.json()
    assert retry.headers.get("Idempotent-Replayed") == "true"
    assert "Idempotent-Replayed" not in first.headers
    # Le chiavi sono per utente: la stessa chiave di Giulia è un'altra spesa
    assert other_user.status_code == 201
    assert other_user.json()["id"] != first.json()["id"]
    listed = await client.get(_url(trip), headers=marco.headers)
    assert len(listed.json()) == 2


async def test_reused_idempotency_key_with_other_data_is_rejected(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    key = str(uuid4())

    await _post(client, trip, marco, key=key)
    reused = await _post(client, trip, marco, key=key, amount_original="120.00")
    invalid = await _post(client, trip, marco, key="non-un-uuid")

    assert reused.status_code == 409
    assert reused.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert invalid.status_code == 422


# ----------------------------------------------------------- lettura e filtri


async def test_list_filters_and_order(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _confirmed_item(client, trip, marco, estimated_cost_original="300")
    dinner = await _create(client, trip, marco, expense_date="2026-08-11T12:00:00Z")
    taxi = await _create(
        client,
        trip,
        giulia,
        description="Taxi dall'aeroporto",
        category="TRANSPORT",
        expense_date="2026-08-10T12:00:00Z",
    )
    flat = await _create(
        client,
        trip,
        marco,
        description="Saldo appartamento",
        category="ACCOMMODATION",
        expense_date="2026-08-12T12:00:00Z",
        amount_original="300.00",
        linked_item_id=item["id"],
    )

    async def ids(**params: str) -> list[str]:
        response = await client.get(_url(trip), params=params, headers=marco.headers)
        assert response.status_code == 200, response.text
        return [expense["id"] for expense in response.json()]

    assert await ids() == [flat["id"], dinner["id"], taxi["id"]]
    assert await ids(category="TRANSPORT") == [taxi["id"]]
    assert await ids(payer_id=giulia.id) == [taxi["id"]]
    assert await ids(linked_item_id=item["id"]) == [flat["id"]]
    assert flat["linked_item_title"] == "Appartamento Alfama"
    assert flat["is_deposit"] is False


# ------------------------------------------------------------------- modifica


async def test_edit_description_keeps_splits(client: AsyncClient, db_session: AsyncSession) -> None:
    trip, marco, giulia, luca = await _setup(client)
    expense = await _create(
        client,
        trip,
        marco,
        amount_original="10.00",
        split_mode="SELECTIVE",
        participants=[marco.id, giulia.id, luca.id],
    )

    response = await client.patch(
        _url(trip, f"/{expense['id']}"),
        json={
            "description": "Cena a Belém",
            "amount_original": "10.00",
            "split_mode": "SELECTIVE",
            "participants": [marco.id, giulia.id, luca.id],
        },
        headers=marco.headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["description"] == "Cena a Belém"
    # Stessi dati di divisione: nessun ricalcolo, il centesimo resta dov'era
    assert _owed(body) == _owed(expense)
    logs = list(
        await db_session.scalars(
            select(AuditLog).where(AuditLog.entity_id == expense["id"], AuditLog.action == "UPDATE")
        )
    )
    assert len(logs) == 1
    assert logs[0].old_values == {"description": "Cena al Time Out Market"}
    assert logs[0].new_values == {"description": "Cena a Belém"}


async def test_edit_amount_recomputes_payer_and_splits(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    expense = await _create(client, trip, marco)

    response = await client.patch(
        _url(trip, f"/{expense['id']}"), json={"amount_original": "90.00"}, headers=marco.headers
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["amount_base"] == "90.00"
    assert body["payers"][0]["amount_paid_base"] == "90.00"
    assert _owed(body) == {"Giulia": "45.00", "Marco": "45.00"}

    switched = await client.patch(
        _url(trip, f"/{expense['id']}"),
        json={
            "split_mode": "EXACT",
            "splits": [
                {"user_id": marco.id, "amount_owed_base": "60.00"},
                {"user_id": giulia.id, "amount_owed_base": "30.00"},
            ],
        },
        headers=marco.headers,
    )
    assert switched.status_code == 200, switched.text
    assert switched.json()["split_mode"] == "EXACT"
    assert _owed(switched.json()) == {"Giulia": "30.00", "Marco": "60.00"}

    stale = await client.patch(
        _url(trip, f"/{expense['id']}"), json={"amount_original": "95.00"}, headers=marco.headers
    )
    assert stale.status_code == 409
    assert stale.json()["error"]["code"] == "SPLIT_SUM_MISMATCH"


async def test_edit_amount_with_several_payers_needs_new_payers(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    expense = await _create(
        client,
        trip,
        marco,
        payers=[
            {"user_id": marco.id, "amount_paid_base": "50.00"},
            {"user_id": giulia.id, "amount_paid_base": "50.00"},
        ],
    )

    response = await client.patch(
        _url(trip, f"/{expense['id']}"), json={"amount_original": "80.00"}, headers=marco.headers
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "PAYERS_SUM_MISMATCH"


async def test_only_author_payer_or_admin_can_edit(client: AsyncClient) -> None:
    trip, marco, giulia, luca = await _setup(client)
    expense = await _create(client, trip, giulia)
    url = _url(trip, f"/{expense['id']}")

    by_luca = await client.patch(url, json={"description": "x"}, headers=luca.headers)
    by_admin = await client.patch(url, json={"description": "Cena"}, headers=marco.headers)
    luca_deletes = await client.delete(url, headers=luca.headers)

    assert by_luca.status_code == 403
    assert by_admin.status_code == 200
    assert luca_deletes.status_code == 403


async def test_delete_is_soft_and_audited(client: AsyncClient, db_session: AsyncSession) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    expense = await _create(client, trip, marco)
    url = _url(trip, f"/{expense['id']}")

    deleted = await client.delete(url, headers=marco.headers)

    assert deleted.status_code == 204
    assert (await client.get(url, headers=marco.headers)).status_code == 404
    assert (await client.get(_url(trip), headers=marco.headers)).json() == []
    actions = [
        (log.action, log.old_values, log.new_values)
        for log in await db_session.scalars(
            select(AuditLog).where(AuditLog.entity_id == expense["id"]).order_by(AuditLog.id)
        )
    ]
    assert [action for action, _, _ in actions] == ["CREATE", "DELETE"]
    created = actions[0][2]
    assert created is not None
    assert created["amount_base"] == "100.00"
    assert created["payers"] == {marco.id: "100.00"}
    assert set(created["splits"].values()) == {"50.00"}
    assert actions[1][1] is not None and actions[1][1]["description"] == "Cena al Time Out Market"


# --------------------------------------------------------- budget e tappe


async def test_spent_enters_the_personal_budget(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    await _create(client, trip, giulia, amount_original="200.00", category="FOOD")

    marco_budget = await _summary(client, trip, marco)
    giulia_budget = await _summary(client, trip, giulia)

    assert marco_budget["personal"]["spent"] == "100.00"
    assert marco_budget["personal"]["remaining"] == "900.00"
    assert marco_budget["personal"]["by_category"]["FOOD"] == {
        "spent": "100.00",
        "planned": "0.00",
    }
    # Giulia ha pagato 200 ma la sua quota è 100: il budget conta la quota, non l'esborso
    assert giulia_budget["personal"]["spent"] == "100.00"
    assert giulia_budget["personal"]["utilization_pct"] == 20.0


async def test_deposit_and_full_payment_move_cost_from_planned_to_spent(
    client: AsyncClient,
) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _confirmed_item(client, trip, marco, estimated_cost_original="800")
    before = await _summary(client, trip, marco)

    deposit = await _create(
        client,
        trip,
        marco,
        description="Acconto appartamento",
        category="ACCOMMODATION",
        amount_original="200.00",
        linked_item_id=item["id"],
        is_deposit=True,
    )
    with_deposit = await _summary(client, trip, marco)
    items = await client.get(f"/api/v1/trips/{trip['id']}/items", headers=marco.headers)

    assert before["personal"]["planned"] == "400.00"
    # Acconto 200 in S (100 a testa), restano 600 da pagare in P (300 a testa)
    assert with_deposit["personal"]["spent"] == "100.00"
    assert with_deposit["personal"]["planned"] == "300.00"
    assert items.json()[0]["paid_amount_base"] == "200.00"
    assert items.json()[0]["payment_status"] == "DEPOSIT"

    await _create(
        client,
        trip,
        giulia,
        description="Saldo appartamento",
        category="ACCOMMODATION",
        amount_original="640.00",
        linked_item_id=item["id"],
    )
    paid = await _summary(client, trip, marco)
    items = await client.get(f"/api/v1/trips/{trip['id']}/items", headers=marco.headers)

    # Pagamento completo: la tappa esce da P, in S c'è il costo reale (420 a testa)
    assert paid["personal"]["planned"] == "0.00"
    assert paid["personal"]["spent"] == "420.00"
    assert items.json()[0]["payment_status"] == "PAID"
    assert items.json()[0]["paid_amount_base"] == "840.00"

    # Eliminando l'acconto resta il saldo: la tappa è ancora pagata
    await client.delete(_url(trip, f"/{deposit['id']}"), headers=marco.headers)
    after_delete = await _summary(client, trip, marco)
    assert after_delete["personal"]["spent"] == "320.00"
    assert after_delete["personal"]["planned"] == "0.00"


async def test_semaphore_counts_spent_and_planned(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    await _confirmed_item(client, trip, marco, estimated_cost_original="600")
    await _create(client, trip, marco, amount_original="300.00")

    body = await _summary(client, trip, marco)

    # Giulia: 150 spesi + 300 pianificati su 500 = 90% -> giallo
    assert body["group_semaphore"]["status"] == "YELLOW"


async def test_viewer_sees_no_payment_info_on_items(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    item = await _confirmed_item(client, trip, marco, estimated_cost_original="100")
    await _create(client, trip, marco, linked_item_id=item["id"])
    await client.patch(
        f"/api/v1/trips/{trip['id']}/members/{giulia.id}",
        json={"role": "VIEWER"},
        headers=marco.headers,
    )

    items = await client.get(f"/api/v1/trips/{trip['id']}/items", headers=giulia.headers)

    assert items.json()[0]["paid_amount_base"] is None
    assert items.json()[0]["payment_status"] is None


# ------------------------------------------------- uscita ed eliminazione


async def test_leaving_with_expenses_keeps_an_open_balance(client: AsyncClient) -> None:
    trip, marco, giulia, luca = await _setup(client)
    await _create(client, trip, giulia, amount_original="90.00")

    giulia_leaves = await client.post(
        f"/api/v1/trips/{trip['id']}/members/me/leave", headers=giulia.headers
    )
    luca_leaves = await client.post(
        f"/api/v1/trips/{trip['id']}/members/me/leave", headers=luca.headers
    )

    assert giulia_leaves.status_code == 200
    assert giulia_leaves.json() == {
        "participation_status": "WITHDRAWN_OPEN_BALANCE",
        "open_balance": "45.00",
    }
    assert luca_leaves.json() == {"participation_status": "LEFT", "open_balance": "0.00"}

    # Chi si è ritirato vede ancora le spese ma non ne aggiunge
    assert (await client.get(_url(trip), headers=giulia.headers)).status_code == 200
    blocked = await _post(client, trip, giulia)
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "MEMBER_NOT_ACTIVE"
    # E non entra più nella divisione in parti uguali
    after = await _create(client, trip, marco, amount_original="30.00")
    assert _owed(after) == {"Marco": "30.00"}


async def test_debtor_leaving_has_negative_balance(client: AsyncClient) -> None:
    trip, marco, giulia, _luca = await _setup(client)
    await _create(client, trip, marco, amount_original="90.00")

    response = await client.post(
        f"/api/v1/trips/{trip['id']}/members/me/leave", headers=giulia.headers
    )

    assert response.json() == {
        "participation_status": "WITHDRAWN_OPEN_BALANCE",
        "open_balance": "-45.00",
    }


async def test_trip_with_expenses_cannot_be_deleted(client: AsyncClient) -> None:
    trip, marco, _giulia, _luca = await _setup(client)
    expense = await _create(client, trip, marco)

    blocked = await client.delete(f"/api/v1/trips/{trip['id']}", headers=marco.headers)
    await client.delete(_url(trip, f"/{expense['id']}"), headers=marco.headers)
    allowed = await client.delete(f"/api/v1/trips/{trip['id']}", headers=marco.headers)

    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "TRIP_HAS_EXPENSES"
    assert allowed.status_code == 204

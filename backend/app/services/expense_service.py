"""Spese reali: paganti, divisione delle quote, centesimo residuo e idempotenza.

Regole (docs/01-product/regole_di_business, §5):
- La somma dei paganti e quella delle quote coincidono sempre con il totale.
- I calcoli si fanno in centesimi interi: le quote si troncano al centesimo e i
  centesimi avanzati vanno, uno a testa, a chi finora ne ha ricevuti meno
  (a parità, a chi è entrato prima nel viaggio). Il contatore è in trip_members.
- In v0.1 le spese sono nella valuta del viaggio: tasso congelato 1.
- Ogni creazione, modifica o eliminazione finisce nello storico.
"""

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_FLOOR, Decimal
from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import delete, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import (
    AuditAction,
    AuditEntity,
    Expense,
    ExpensePayer,
    ExpenseSplit,
    IdempotencyKey,
    ItemCategory,
    MemberRole,
    ParticipationStatus,
    SplitMode,
    TripItem,
    TripMember,
    User,
)
from app.schemas.expense import (
    ExpenseCreate,
    ExpenseOut,
    ExpensePayerOut,
    ExpenseSplitOut,
    ExpenseUpdate,
    SplitIn,
    check_split_inputs,
)
from app.services import audit_service
from app.services.trip_service import ACTIVE_STATUSES, TripAccess

CENT = Decimal("0.01")
HUNDRED = Decimal(100)
FROZEN_RATE = Decimal("1.000000")
CREATED = status.HTTP_201_CREATED
SPLIT_FIELDS = frozenset({"amount_original", "split_mode", "participants", "splits"})
PAYER_FIELDS = frozenset({"amount_original", "payers"})


# ---------------------------------------------------------------------- errori


def _expense_not_found() -> AppError:
    return AppError("RESOURCE_NOT_FOUND", "Spesa non trovata.", status.HTTP_404_NOT_FOUND)


def _field_error(field: str, message: str) -> AppError:
    return AppError(
        "VALIDATION_ERROR",
        message,
        422,
        details={"fields": [{"loc": ["body", field], "msg": message, "type": "value_error"}]},
    )


def _money(value: Decimal) -> str:
    return f"{value:.2f}"


def _payers_mismatch(expected: Decimal, actual: Decimal, currency: str) -> AppError:
    return AppError(
        "PAYERS_SUM_MISMATCH",
        f"La somma pagata ({_money(actual)} {currency}) non coincide con il totale della spesa "
        f"({_money(expected)} {currency}).",
        status.HTTP_409_CONFLICT,
        details={"expected": _money(expected), "actual": _money(actual)},
    )


def _split_mismatch(expected: Decimal, actual: Decimal, unit: str) -> AppError:
    return AppError(
        "SPLIT_SUM_MISMATCH",
        f"La somma delle quote ({_money(actual)} {unit}) non coincide con il totale "
        f"({_money(expected)} {unit}).",
        status.HTTP_409_CONFLICT,
        details={"expected": _money(expected), "actual": _money(actual)},
    )


def _not_active() -> AppError:
    return AppError(
        "MEMBER_NOT_ACTIVE",
        "Ti sei ritirato dal viaggio: puoi consultare le spese ma non modificarle.",
        status.HTTP_409_CONFLICT,
    )


# ------------------------------------------------------- divisione delle quote


def _cents(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value())


def _from_cents(cents: int) -> Decimal:
    return (Decimal(cents) / 100).quantize(CENT)


def _penny_order(members: dict[UUID, TripMember], people: Iterable[UUID]) -> list[UUID]:
    """Chi ha ricevuto meno centesimi extra viene prima; a parità chi è entrato prima."""
    far_future = datetime.max.replace(tzinfo=UTC)

    def key(user_id: UUID) -> tuple[int, datetime, str]:
        member = members.get(user_id)
        if member is None:
            return (2**31, far_future, str(user_id))
        return (member.penny_allocation_count, member.joined_at, str(user_id))

    return sorted(people, key=key)


def _distribute(
    total_cents: int, base: dict[UUID, int], members: dict[UUID, TripMember]
) -> tuple[dict[UUID, int], list[UUID]]:
    """Assegna i centesimi avanzati dopo il troncamento. Ritorna quote e beneficiari."""
    remainder = total_cents - sum(base.values())
    winners = _penny_order(members, base)[:remainder]
    result = dict(base)
    for user_id in winners:
        result[user_id] += 1
    return result, winners


@dataclass(frozen=True)
class _Division:
    owed: dict[UUID, Decimal]
    shares: dict[UUID, Decimal | None]
    penny_winners: list[UUID]


def _equal_division(
    amount: Decimal, people: Sequence[UUID], members: dict[UUID, TripMember]
) -> _Division:
    total = _cents(amount)
    each = total // len(people)
    cents, winners = _distribute(total, dict.fromkeys(people, each), members)
    return _Division(
        owed={user_id: _from_cents(value) for user_id, value in cents.items()},
        shares=dict.fromkeys(people),
        penny_winners=winners,
    )


def _percentage_division(
    amount: Decimal, percentages: dict[UUID, Decimal], members: dict[UUID, TripMember], unit: str
) -> _Division:
    total_pct = sum(percentages.values(), Decimal(0))
    if total_pct != HUNDRED:
        raise _split_mismatch(HUNDRED, total_pct, unit)
    total = _cents(amount)
    base = {
        user_id: int((Decimal(total) * pct / HUNDRED).to_integral_value(rounding=ROUND_FLOOR))
        for user_id, pct in percentages.items()
    }
    cents, winners = _distribute(total, base, members)
    return _Division(
        owed={user_id: _from_cents(value) for user_id, value in cents.items()},
        shares=dict(percentages),
        penny_winners=winners,
    )


def _exact_division(amount: Decimal, amounts: dict[UUID, Decimal], currency: str) -> _Division:
    total = sum(amounts.values(), Decimal(0))
    if total != amount:
        raise _split_mismatch(amount, total, currency)
    return _Division(owed=dict(amounts), shares=dict.fromkeys(amounts), penny_winners=[])


# ---------------------------------------------------------------------- helper


@dataclass(frozen=True)
class _SplitInputs:
    """Dati di divisione già risolti: persone per EQUAL/SELECTIVE, valori per gli altri."""

    mode: SplitMode
    people: tuple[UUID, ...] = ()
    values: tuple[tuple[UUID, Decimal], ...] = ()


async def _lock_members(db: AsyncSession, trip_id: UUID) -> dict[UUID, TripMember]:
    # Ordine fisso dei lock: due spese in parallelo non si bloccano a vicenda
    rows = await db.scalars(
        select(TripMember)
        .where(
            TripMember.trip_id == trip_id,
            TripMember.participation_status != ParticipationStatus.LEFT,
        )
        .order_by(TripMember.user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return {member.user_id: member for member in rows}


def _travellers(members: dict[UUID, TripMember]) -> set[UUID]:
    return {
        user_id
        for user_id, member in members.items()
        if member.participation_status in ACTIVE_STATUSES and member.role != MemberRole.VIEWER
    }


def _confirmed_travellers(members: dict[UUID, TripMember]) -> list[UUID]:
    return [
        user_id
        for user_id, member in members.items()
        if member.participation_status == ParticipationStatus.CONFIRMED
        and member.role != MemberRole.VIEWER
    ]


def _check_people(field: str, people: Iterable[UUID], allowed: set[UUID]) -> None:
    if any(user_id not in allowed for user_id in people):
        raise _field_error(
            field, "Le persone indicate devono essere viaggiatori attivi di questo viaggio."
        )


def _require_active(access: TripAccess) -> None:
    if access.member.participation_status not in ACTIVE_STATUSES:
        raise _not_active()


def _check_currency(access: TripAccess, currency: str | None) -> str:
    base = access.trip.base_currency
    if currency is not None and currency != base:
        raise _field_error(
            "currency_original",
            f"In questa versione le spese usano la valuta del viaggio ({base}).",
        )
    return base


async def _check_linked_item(db: AsyncSession, access: TripAccess, item_id: UUID | None) -> None:
    if item_id is None:
        return
    found = await db.scalar(
        select(exists().where(TripItem.id == item_id, TripItem.trip_id == access.trip.id))
    )
    if not found:
        raise _field_error("linked_item_id", "La tappa collegata non esiste in questo viaggio.")


def _resolve_payers(
    access: TripAccess,
    amount: Decimal,
    payers: dict[UUID, Decimal] | None,
    allowed: set[UUID],
) -> dict[UUID, Decimal]:
    resolved = payers if payers is not None else {access.user.id: amount}
    _check_people("payers", resolved, allowed)
    paid = sum(resolved.values(), Decimal(0))
    if paid != amount:
        raise _payers_mismatch(amount, paid, access.trip.base_currency)
    return resolved


def _divide(
    access: TripAccess,
    amount: Decimal,
    inputs: _SplitInputs,
    members: dict[UUID, TripMember],
    allowed: set[UUID],
) -> _Division:
    currency = access.trip.base_currency
    if inputs.mode in (SplitMode.EQUAL, SplitMode.SELECTIVE):
        if not inputs.people:
            raise _field_error(
                "split_mode", "Nessun viaggiatore confermato: scegli tu le persone (SELECTIVE)."
            )
        _check_people("participants", inputs.people, allowed)
        return _equal_division(amount, inputs.people, members)
    values = dict(inputs.values)
    _check_people("splits", values, allowed)
    if inputs.mode == SplitMode.PERCENTAGE:
        return _percentage_division(amount, values, members, "%")
    return _exact_division(amount, values, currency)


def _explicit_inputs(
    mode: SplitMode,
    participants: list[UUID] | None,
    splits: list[SplitIn] | None,
    members: dict[UUID, TripMember],
) -> _SplitInputs:
    if mode == SplitMode.EQUAL:
        return _SplitInputs(mode, people=tuple(_confirmed_travellers(members)))
    if mode == SplitMode.SELECTIVE:
        return _SplitInputs(mode, people=tuple(participants or ()))
    field = "share_value" if mode == SplitMode.PERCENTAGE else "amount_owed_base"
    return _SplitInputs(
        mode, values=tuple((split.user_id, getattr(split, field)) for split in splits or ())
    )


async def _replace_lines(
    db: AsyncSession,
    expense: Expense,
    payers: dict[UUID, Decimal],
    division: _Division,
    members: dict[UUID, TripMember],
) -> None:
    await db.execute(delete(ExpensePayer).where(ExpensePayer.expense_id == expense.id))
    await db.execute(delete(ExpenseSplit).where(ExpenseSplit.expense_id == expense.id))
    db.add_all(
        ExpensePayer(expense_id=expense.id, user_id=user_id, amount_paid_base=amount)
        for user_id, amount in payers.items()
    )
    db.add_all(
        ExpenseSplit(
            expense_id=expense.id,
            user_id=user_id,
            amount_owed_base=owed,
            share_value=division.shares.get(user_id),
        )
        for user_id, owed in division.owed.items()
    )
    for user_id in division.penny_winners:
        if user_id in members:
            members[user_id].penny_allocation_count += 1


async def _current_lines(
    db: AsyncSession, expense_id: UUID
) -> tuple[dict[UUID, Decimal], dict[UUID, tuple[Decimal, Decimal | None]]]:
    payers = {
        user_id: amount
        for user_id, amount in await db.execute(
            select(ExpensePayer.user_id, ExpensePayer.amount_paid_base).where(
                ExpensePayer.expense_id == expense_id
            )
        )
    }
    splits = {
        user_id: (owed, share)
        for user_id, owed, share in await db.execute(
            select(
                ExpenseSplit.user_id, ExpenseSplit.amount_owed_base, ExpenseSplit.share_value
            ).where(ExpenseSplit.expense_id == expense_id)
        )
    }
    return payers, splits


def _snapshot(
    expense: Expense,
    payers: dict[UUID, Decimal],
    owed: dict[UUID, Decimal],
) -> dict[str, Any]:
    return {
        "description": expense.description,
        "category": expense.category,
        "expense_date": expense.expense_date,
        "amount_base": expense.amount_base,
        "split_mode": expense.split_mode,
        "linked_item_id": expense.linked_item_id,
        "is_deposit": expense.is_deposit,
        "payers": payers,
        "splits": owed,
    }


def _audit(
    db: AsyncSession,
    access: TripAccess,
    expense: Expense,
    action: AuditAction,
    old: dict[str, Any] | None,
    new: dict[str, Any] | None,
) -> None:
    audit_service.record(
        db,
        trip_id=access.trip.id,
        actor_id=access.user.id,
        entity_type=AuditEntity.EXPENSE,
        entity_id=expense.id,
        action=action,
        old=old,
        new=new,
    )


async def _get_expense(db: AsyncSession, access: TripAccess, expense_id: UUID) -> Expense:
    expense = await db.scalar(
        select(Expense)
        .where(
            Expense.id == expense_id,
            Expense.trip_id == access.trip.id,
            Expense.deleted_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )
    if expense is None:
        raise _expense_not_found()
    return expense


def _check_can_edit(access: TripAccess, expense: Expense, payer_ids: Iterable[UUID]) -> None:
    me = access.user.id
    if access.member.role == MemberRole.ADMIN or expense.created_by == me or me in payer_ids:
        return
    raise AppError(
        "FORBIDDEN_ROLE",
        "Puoi modificare o eliminare solo le spese che hai inserito o pagato.",
        status.HTTP_403_FORBIDDEN,
    )


# ---------------------------------------------------------------------- lettura


async def _build(
    db: AsyncSession, access: TripAccess, expenses: Sequence[Expense]
) -> list[ExpenseOut]:
    if not expenses:
        return []
    ids = [expense.id for expense in expenses]
    payers: dict[UUID, list[ExpensePayerOut]] = defaultdict(list)
    for expense_id, user_id, name, amount in await db.execute(
        select(
            ExpensePayer.expense_id,
            ExpensePayer.user_id,
            User.display_name,
            ExpensePayer.amount_paid_base,
        )
        .join(User, User.id == ExpensePayer.user_id)
        .where(ExpensePayer.expense_id.in_(ids))
        .order_by(User.display_name, ExpensePayer.user_id)
    ):
        payers[expense_id].append(
            ExpensePayerOut(user_id=user_id, display_name=name, amount_paid_base=amount)
        )
    splits: dict[UUID, list[ExpenseSplitOut]] = defaultdict(list)
    for expense_id, user_id, name, owed, share in await db.execute(
        select(
            ExpenseSplit.expense_id,
            ExpenseSplit.user_id,
            User.display_name,
            ExpenseSplit.amount_owed_base,
            ExpenseSplit.share_value,
        )
        .join(User, User.id == ExpenseSplit.user_id)
        .where(ExpenseSplit.expense_id.in_(ids))
        .order_by(User.display_name, ExpenseSplit.user_id)
    ):
        splits[expense_id].append(
            ExpenseSplitOut(
                user_id=user_id, display_name=name, amount_owed_base=owed, share_value=share
            )
        )
    item_ids = {expense.linked_item_id for expense in expenses if expense.linked_item_id}
    titles: dict[UUID, str] = {}
    if item_ids:
        titles = {
            item_id: title
            for item_id, title in await db.execute(
                select(TripItem.id, TripItem.title).where(TripItem.id.in_(item_ids))
            )
        }
    creator_ids = {expense.created_by for expense in expenses}
    names = {
        user_id: name
        for user_id, name in await db.execute(
            select(User.id, User.display_name).where(User.id.in_(creator_ids))
        )
    }
    me = access.user.id
    result: list[ExpenseOut] = []
    for expense in expenses:
        expense_splits = splits[expense.id]
        my_share = next(
            (split.amount_owed_base for split in expense_splits if split.user_id == me),
            Decimal("0.00"),
        )
        result.append(
            ExpenseOut(
                id=expense.id,
                description=expense.description,
                category=ItemCategory(expense.category),
                expense_date=expense.expense_date,
                amount_original=expense.amount_original,
                currency_original=expense.currency_original,
                exchange_rate_frozen=expense.exchange_rate_frozen,
                amount_base=expense.amount_base,
                is_bank_override=expense.is_bank_override,
                split_mode=SplitMode(expense.split_mode),
                linked_item_id=expense.linked_item_id,
                linked_item_title=titles.get(expense.linked_item_id)
                if expense.linked_item_id
                else None,
                is_deposit=expense.is_deposit,
                payers=payers[expense.id],
                splits=expense_splits,
                my_share=my_share,
                created_by=expense.created_by,
                created_by_name=names.get(expense.created_by, ""),
                created_at=expense.created_at,
                updated_at=expense.updated_at,
            )
        )
    return result


async def _expense_out(db: AsyncSession, access: TripAccess, expense: Expense) -> ExpenseOut:
    return (await _build(db, access, [expense]))[0]


async def list_expenses(
    db: AsyncSession,
    access: TripAccess,
    *,
    category: ItemCategory | None = None,
    payer_id: UUID | None = None,
    linked_item_id: UUID | None = None,
) -> list[ExpenseOut]:
    query = select(Expense).where(Expense.trip_id == access.trip.id, Expense.deleted_at.is_(None))
    if category is not None:
        query = query.where(Expense.category == category)
    if linked_item_id is not None:
        query = query.where(Expense.linked_item_id == linked_item_id)
    if payer_id is not None:
        query = query.where(
            exists().where(ExpensePayer.expense_id == Expense.id, ExpensePayer.user_id == payer_id)
        )
    expenses = list(
        await db.scalars(query.order_by(Expense.expense_date.desc(), Expense.created_at.desc()))
    )
    return await _build(db, access, expenses)


async def get_expense(db: AsyncSession, access: TripAccess, expense_id: UUID) -> ExpenseOut:
    return await _expense_out(db, access, await _get_expense(db, access, expense_id))


# ------------------------------------------------------------------ idempotenza


@dataclass(frozen=True)
class WriteResult:
    status_code: int
    body: dict[str, Any]
    replayed: bool = False


def _request_hash(endpoint: str, payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"{endpoint}\n{canonical}".encode()).hexdigest()


async def _lock_key(db: AsyncSession, user_id: UUID, key: UUID) -> None:
    # Due richieste con la stessa chiave si mettono in fila: la seconda trova la risposta
    digest = hashlib.sha256(f"idempotency:{user_id}:{key}".encode()).digest()
    await db.execute(select(func.pg_advisory_xact_lock(int.from_bytes(digest[:8], signed=True))))


async def _stored_response(
    db: AsyncSession, user_id: UUID, key: UUID, request_hash: str
) -> WriteResult | None:
    stored = await db.get(IdempotencyKey, (user_id, key), populate_existing=True)
    if stored is None:
        return None
    if stored.expires_at <= datetime.now(UTC):
        await db.delete(stored)
        await db.flush()
        return None
    if stored.request_hash != request_hash:
        raise AppError(
            "IDEMPOTENCY_KEY_REUSED",
            "Questa richiesta è già stata usata con dati diversi: riapri il form e riprova.",
            status.HTTP_409_CONFLICT,
        )
    return WriteResult(stored.response_status, stored.response_body, replayed=True)


# -------------------------------------------------------------------- scrittura


async def create_expense(
    db: AsyncSession, access: TripAccess, data: ExpenseCreate, idempotency_key: UUID | None
) -> WriteResult:
    _require_active(access)
    endpoint = f"POST /trips/{access.trip.id}/expenses"
    request_hash = _request_hash(endpoint, data.model_dump(mode="json"))
    if idempotency_key is not None:
        await _lock_key(db, access.user.id, idempotency_key)
        stored = await _stored_response(db, access.user.id, idempotency_key, request_hash)
        if stored is not None:
            await db.commit()
            return stored

    currency = _check_currency(access, data.currency_original)
    await _check_linked_item(db, access, data.linked_item_id)
    members = await _lock_members(db, access.trip.id)
    allowed = _travellers(members)
    amount = data.amount_original
    payers = _resolve_payers(
        access,
        amount,
        None if data.payers is None else {p.user_id: p.amount_paid_base for p in data.payers},
        allowed,
    )
    division = _divide(
        access,
        amount,
        _explicit_inputs(data.split_mode, data.participants, data.splits, members),
        members,
        allowed,
    )

    expense = Expense(
        trip_id=access.trip.id,
        linked_item_id=data.linked_item_id,
        is_deposit=data.is_deposit and data.linked_item_id is not None,
        description=data.description,
        category=data.category,
        expense_date=data.expense_date,
        amount_original=amount,
        currency_original=currency,
        exchange_rate_frozen=FROZEN_RATE,
        amount_base=amount,
        is_bank_override=False,
        split_mode=data.split_mode,
        created_by=access.user.id,
    )
    db.add(expense)
    await db.flush()
    await _replace_lines(db, expense, payers, division, members)
    _audit(db, access, expense, AuditAction.CREATE, None, _snapshot(expense, payers, division.owed))
    await db.flush()
    await db.refresh(expense)

    body = (await _expense_out(db, access, expense)).model_dump(mode="json")
    if idempotency_key is not None:
        await db.execute(
            delete(IdempotencyKey).where(
                IdempotencyKey.user_id == access.user.id,
                IdempotencyKey.expires_at <= func.now(),
            )
        )
        db.add(
            IdempotencyKey(
                user_id=access.user.id,
                idempotency_key=idempotency_key,
                endpoint=endpoint,
                request_hash=request_hash,
                response_status=CREATED,
                response_body=body,
            )
        )
    await db.commit()
    return WriteResult(CREATED, body)


def _same_inputs(
    inputs: _SplitInputs,
    amount: Decimal,
    expense: Expense,
    splits: dict[UUID, tuple[Decimal, Decimal | None]],
) -> bool:
    if amount != expense.amount_base or inputs.mode != expense.split_mode:
        return False
    if inputs.mode in (SplitMode.EQUAL, SplitMode.SELECTIVE):
        return set(inputs.people) == set(splits)
    index = 1 if inputs.mode == SplitMode.PERCENTAGE else 0
    return dict(inputs.values) == {user_id: line[index] for user_id, line in splits.items()}


def _current_inputs(
    expense: Expense, splits: dict[UUID, tuple[Decimal, Decimal | None]]
) -> _SplitInputs:
    mode = SplitMode(expense.split_mode)
    if mode in (SplitMode.EQUAL, SplitMode.SELECTIVE):
        return _SplitInputs(mode, people=tuple(splits))
    if mode == SplitMode.PERCENTAGE:
        return _SplitInputs(
            mode, values=tuple((uid, share or Decimal(0)) for uid, (_, share) in splits.items())
        )
    return _SplitInputs(mode, values=tuple((uid, owed) for uid, (owed, _) in splits.items()))


async def update_expense(
    db: AsyncSession, access: TripAccess, expense_id: UUID, data: ExpenseUpdate
) -> ExpenseOut:
    _require_active(access)
    expense = await _get_expense(db, access, expense_id)
    old_payers, old_splits = await _current_lines(db, expense.id)
    _check_can_edit(access, expense, old_payers)
    fields = data.model_fields_set

    if "currency_original" in fields:
        _check_currency(access, data.currency_original)
    if "linked_item_id" in fields:
        await _check_linked_item(db, access, data.linked_item_id)

    old = _snapshot(expense, old_payers, {uid: line[0] for uid, line in old_splits.items()})
    amount = data.amount_original if data.amount_original is not None else expense.amount_base
    payers = old_payers
    division: _Division | None = None

    if fields & (SPLIT_FIELDS | PAYER_FIELDS):
        members = await _lock_members(db, access.trip.id)
        # Chi è già nella spesa resta ammesso anche se nel frattempo si è ritirato
        allowed = _travellers(members) | set(old_payers) | set(old_splits)

        if fields & PAYER_FIELDS:
            if data.payers is not None:
                new_payers = {p.user_id: p.amount_paid_base for p in data.payers}
            elif len(old_payers) == 1:
                # Un solo pagante: segue il nuovo totale
                new_payers = dict.fromkeys(old_payers, amount)
            else:
                new_payers = old_payers
            payers = _resolve_payers(access, amount, new_payers, allowed)

        if fields & SPLIT_FIELDS:
            mode = data.split_mode or SplitMode(expense.split_mode)
            explicit = bool(fields & {"participants", "splits"}) or mode != expense.split_mode
            if explicit:
                try:
                    check_split_inputs(mode, data.participants, data.splits)
                except ValueError as exc:
                    raise _field_error("split_mode", str(exc)) from None
            if explicit and not (mode == SplitMode.EQUAL == expense.split_mode):
                inputs = _explicit_inputs(mode, data.participants, data.splits, members)
            else:
                # Stessa modalità: si ridivide tra le stesse persone (le spese in parti
                # uguali restano tra chi c'era quando sono state registrate)
                inputs = _current_inputs(expense, old_splits)
            if not _same_inputs(inputs, amount, expense, old_splits):
                division = _divide(access, amount, inputs, members, allowed)
                expense.split_mode = inputs.mode

        if division is None and payers != old_payers:
            # Cambiano solo i paganti: le quote restano quelle salvate
            division = _Division(
                owed={uid: line[0] for uid, line in old_splits.items()},
                shares={uid: line[1] for uid, line in old_splits.items()},
                penny_winners=[],
            )
        if division is not None:
            await _replace_lines(db, expense, payers, division, members)

    for field in ("description", "category", "expense_date"):
        if field in fields:
            setattr(expense, field, getattr(data, field))
    if data.amount_original is not None:
        expense.amount_original = amount
        expense.amount_base = amount
    if "linked_item_id" in fields:
        expense.linked_item_id = data.linked_item_id
    if data.is_deposit is not None:
        expense.is_deposit = data.is_deposit
    if expense.linked_item_id is None:
        expense.is_deposit = False

    owed = (
        division.owed
        if division is not None
        else {uid: line[0] for uid, line in old_splits.items()}
    )
    new = _snapshot(expense, payers, owed)
    changed = [key for key in new if new[key] != old[key]]
    if changed:
        _audit(
            db,
            access,
            expense,
            AuditAction.UPDATE,
            {key: old[key] for key in changed},
            {key: new[key] for key in changed},
        )
        expense.updated_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(expense)
    return await _expense_out(db, access, expense)


async def delete_expense(db: AsyncSession, access: TripAccess, expense_id: UUID) -> None:
    _require_active(access)
    expense = await _get_expense(db, access, expense_id)
    payers, splits = await _current_lines(db, expense.id)
    _check_can_edit(access, expense, payers)
    _audit(
        db,
        access,
        expense,
        AuditAction.DELETE,
        _snapshot(expense, payers, {uid: line[0] for uid, line in splits.items()}),
        None,
    )
    expense.deleted_at = datetime.now(UTC)
    await db.commit()

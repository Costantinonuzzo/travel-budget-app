"""Lavagna proposte, voti, conferma nell'itinerario e partecipazione alle tappe.

Regole v0.1: tutti i partecipanti propongono e votano, solo l'ADMIN conferma.
Le schede confermate pesano sul budget di tutti, quindi da quel momento le
modifica e le elimina solo l'ADMIN e ogni cambiamento finisce nello storico.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import (
    AuditAction,
    AuditEntity,
    Expense,
    ItemParticipant,
    ItemStatus,
    ItemVote,
    MemberRole,
    ParticipationStatus,
    PricingMode,
    Trip,
    TripItem,
    TripMember,
    User,
    VoteValue,
)
from app.schemas.item import ItemCreate, ItemOut, ItemUpdate, PaymentStatus, VoteSummary
from app.services import audit_service
from app.services.trip_service import TripAccess

CENT = Decimal("0.01")
ITINERARY_STATUSES = frozenset({ItemStatus.CONFIRMED, ItemStatus.NEEDS_RESCHEDULE})
ITEM_AUDIT_FIELDS = (
    "title",
    "category",
    "status",
    "pricing_mode",
    "estimated_cost_original",
    "start_datetime",
    "end_datetime",
)


# ---------------------------------------------------------------------- errori


def _item_not_found() -> AppError:
    return AppError("RESOURCE_NOT_FOUND", "Scheda non trovata.", status.HTTP_404_NOT_FOUND)


def _forbidden(message: str) -> AppError:
    return AppError("FORBIDDEN_ROLE", message, status.HTTP_403_FORBIDDEN)


def _field_error(field: str, message: str) -> AppError:
    return AppError(
        "VALIDATION_ERROR",
        message,
        422,
        details={"fields": [{"loc": ["body", field], "msg": message, "type": "value_error"}]},
    )


# --------------------------------------------------------------------- helper


def _is_admin(access: TripAccess) -> bool:
    return access.member.role == MemberRole.ADMIN


def _day(value: datetime) -> date:
    # Orari "da orologio" della destinazione salvati come UTC nominale: la data UTC è
    # proprio il giorno del viaggio in cui cade la tappa
    return value.astimezone(UTC).date()


def is_outside_trip_dates(item: TripItem, trip: Trip) -> bool:
    if item.start_datetime is None:
        return False
    first = _day(item.start_datetime)
    last = _day(item.end_datetime or item.start_datetime)
    if trip.start_date is not None and first < trip.start_date:
        return True
    return trip.end_date is not None and last > trip.end_date


def share_of(cost: Decimal, mode: str, participants: int) -> Decimal | None:
    if mode == PricingMode.FIXED_PER_PERSON:
        return cost
    if participants == 0:
        return None
    return (cost / participants).quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class Payments:
    """Spese reali collegate a una scheda."""

    paid: Decimal = Decimal("0.00")
    deposits: Decimal = Decimal("0.00")
    fully_paid: bool = False

    @property
    def status(self) -> PaymentStatus:
        if self.fully_paid:
            return PaymentStatus.PAID
        return PaymentStatus.DEPOSIT if self.deposits > 0 else PaymentStatus.UNPAID


async def load_payments(db: AsyncSession, item_ids: Sequence[UUID]) -> defaultdict[UUID, Payments]:
    payments: defaultdict[UUID, Payments] = defaultdict(Payments)
    if not item_ids:
        return payments
    for linked_id, is_deposit, total in await db.execute(
        select(Expense.linked_item_id, Expense.is_deposit, func.sum(Expense.amount_base))
        .where(Expense.linked_item_id.in_(item_ids), Expense.deleted_at.is_(None))
        .group_by(Expense.linked_item_id, Expense.is_deposit)
    ):
        if linked_id is None:
            continue
        entry = payments[linked_id]
        entry.paid += total
        if is_deposit:
            entry.deposits += total
        else:
            entry.fully_paid = True
    return payments


def _snapshot(item: TripItem, fields: Iterable[str]) -> dict[str, Any]:
    return {field: getattr(item, field) for field in fields}


def _audit_item(
    db: AsyncSession,
    access: TripAccess,
    item: TripItem,
    action: AuditAction,
    old: dict[str, Any] | None,
    new: dict[str, Any] | None,
) -> None:
    audit_service.record(
        db,
        trip_id=access.trip.id,
        actor_id=access.user.id,
        entity_type=AuditEntity.ITEM,
        entity_id=item.id,
        action=action,
        old=old,
        new=new,
    )


async def _get_item(db: AsyncSession, access: TripAccess, item_id: UUID) -> TripItem:
    item = await db.scalar(
        select(TripItem)
        .where(TripItem.id == item_id, TripItem.trip_id == access.trip.id)
        .execution_options(populate_existing=True)
    )
    if item is None:
        raise _item_not_found()
    return item


async def _build(
    db: AsyncSession, access: TripAccess, rows: Sequence[tuple[TripItem, str]]
) -> list[ItemOut]:
    """Arricchisce le schede con voti, partecipanti e quota a testa."""
    if not rows:
        return []
    item_ids = [item.id for item, _ in rows]
    viewer = access.member.role == MemberRole.VIEWER

    vote_counts: dict[UUID, Counter[str]] = defaultdict(Counter)
    my_votes: dict[UUID, str] = {}
    opted_out: dict[UUID, set[UUID]] = defaultdict(set)
    confirmed_members: set[UUID] = set()
    payments: defaultdict[UUID, Payments] = defaultdict(Payments)

    if not viewer:
        payments = await load_payments(db, item_ids)
        for item_id, vote, count in await db.execute(
            select(ItemVote.item_id, ItemVote.vote, func.count())
            .where(ItemVote.item_id.in_(item_ids))
            .group_by(ItemVote.item_id, ItemVote.vote)
        ):
            vote_counts[item_id][vote] = count
        for item_id, vote in await db.execute(
            select(ItemVote.item_id, ItemVote.vote).where(
                ItemVote.item_id.in_(item_ids), ItemVote.user_id == access.user.id
            )
        ):
            my_votes[item_id] = vote
        for item_id, user_id in await db.execute(
            select(ItemParticipant.item_id, ItemParticipant.user_id).where(
                ItemParticipant.item_id.in_(item_ids), ItemParticipant.is_participating.is_(False)
            )
        ):
            opted_out[item_id].add(user_id)
        # In v0.1 le quote si dividono tra i viaggiatori confermati: restano fuori gli
        # "in forse" e i VIEWER (familiari o amici che seguono il viaggio da casa)
        confirmed_members = set(
            await db.scalars(
                select(TripMember.user_id).where(
                    TripMember.trip_id == access.trip.id,
                    TripMember.participation_status == ParticipationStatus.CONFIRMED,
                    TripMember.role != MemberRole.VIEWER,
                )
            )
        )

    result: list[ItemOut] = []
    for item, creator_name in rows:
        economic: dict[str, Any] = {
            "estimated_cost_original": None,
            "original_currency": None,
            "estimated_cost_base": None,
            "share_per_person": None,
            "participants_count": None,
            "my_participation": None,
            "votes": None,
            "my_vote": None,
            "paid_amount_base": None,
            "payment_status": None,
        }
        if not viewer:
            participants = len(confirmed_members - opted_out[item.id])
            counts = vote_counts[item.id]
            economic = {
                "estimated_cost_original": item.estimated_cost_original,
                "original_currency": item.original_currency,
                # v0.1 mono-valuta: tasso 1, il contratto è già pronto per la v1.0
                "estimated_cost_base": item.estimated_cost_original,
                "share_per_person": share_of(
                    item.estimated_cost_original, item.pricing_mode, participants
                ),
                "participants_count": participants,
                "my_participation": access.user.id not in opted_out[item.id],
                "votes": VoteSummary(
                    approve=counts[VoteValue.APPROVE],
                    neutral=counts[VoteValue.NEUTRAL],
                    oppose=counts[VoteValue.OPPOSE],
                ),
                "my_vote": my_votes.get(item.id),
                "paid_amount_base": payments[item.id].paid,
                "payment_status": payments[item.id].status,
            }
        result.append(
            ItemOut(
                id=item.id,
                title=item.title,
                category=item.category,
                status=item.status,
                pricing_mode=item.pricing_mode,
                external_url=item.external_url,
                image_url=item.image_url,
                location_name=item.location_name,
                latitude=item.latitude,
                longitude=item.longitude,
                is_multi_day=item.is_multi_day,
                start_datetime=item.start_datetime,
                end_datetime=item.end_datetime,
                created_by=item.created_by,
                created_by_name=creator_name,
                created_at=item.created_at,
                updated_at=item.updated_at,
                **economic,
            )
        )
    return result


async def _item_out(db: AsyncSession, access: TripAccess, item: TripItem) -> ItemOut:
    creator = await db.scalar(select(User.display_name).where(User.id == item.created_by))
    return (await _build(db, access, [(item, creator or "")]))[0]


# ---------------------------------------------------------------------- lettura


async def list_items(
    db: AsyncSession, access: TripAccess, statuses: frozenset[ItemStatus] | None
) -> list[ItemOut]:
    if access.member.role == MemberRole.VIEWER:
        # I VIEWER vedono solo l'itinerario (confermate e da riprogrammare)
        statuses = (statuses or ITINERARY_STATUSES) & ITINERARY_STATUSES
        if not statuses:
            return []
    query = (
        select(TripItem, User.display_name)
        .join(User, User.id == TripItem.created_by)
        .where(TripItem.trip_id == access.trip.id)
        .order_by(TripItem.created_at)
    )
    if statuses:
        query = query.where(TripItem.status.in_(statuses))
    rows = [(item, name) for item, name in await db.execute(query)]
    return await _build(db, access, rows)


# -------------------------------------------------------------------- scrittura


async def create_item(db: AsyncSession, access: TripAccess, data: ItemCreate) -> ItemOut:
    currency = data.original_currency or access.trip.base_currency
    if currency != access.trip.base_currency:
        raise _field_error(
            "original_currency",
            "In questa versione le proposte usano la valuta del viaggio "
            f"({access.trip.base_currency}).",
        )
    item = TripItem(
        trip_id=access.trip.id,
        created_by=access.user.id,
        title=data.title,
        category=data.category,
        status=ItemStatus.PROPOSAL,
        pricing_mode=data.pricing_mode,
        estimated_cost_original=data.estimated_cost_original,
        original_currency=currency,
        external_url=data.external_url,
        image_url=data.image_url,
        location_name=data.location_name,
        latitude=data.latitude,
        longitude=data.longitude,
        is_multi_day=data.is_multi_day,
        start_datetime=data.start_datetime,
        end_datetime=data.end_datetime,
    )
    db.add(item)
    await db.commit()
    return await _item_out(db, access, item)


async def update_item(
    db: AsyncSession, access: TripAccess, item_id: UUID, data: ItemUpdate
) -> ItemOut:
    item = await _get_item(db, access, item_id)
    in_itinerary = item.status != ItemStatus.PROPOSAL
    if in_itinerary and not _is_admin(access):
        raise _forbidden("Le tappe confermate le modifica solo un admin del viaggio.")

    changes = data.model_dump(exclude_unset=True)
    start = changes.get("start_datetime", item.start_datetime)
    end = changes.get("end_datetime", item.end_datetime)
    if start is not None and end is not None and end < start:
        raise _field_error("end_datetime", "La fine non può precedere l'inizio.")

    changed = {field: value for field, value in changes.items() if getattr(item, field) != value}
    if changed:
        if in_itinerary:
            audited = [field for field in changed if field in ITEM_AUDIT_FIELDS]
            if audited:
                _audit_item(
                    db,
                    access,
                    item,
                    AuditAction.UPDATE,
                    _snapshot(item, audited),
                    {field: changed[field] for field in audited},
                )
        for field, value in changed.items():
            setattr(item, field, value)
        await db.commit()
        await db.refresh(item)
    return await _item_out(db, access, item)


async def delete_item(db: AsyncSession, access: TripAccess, item_id: UUID) -> None:
    item = await _get_item(db, access, item_id)
    own_proposal = item.status == ItemStatus.PROPOSAL and item.created_by == access.user.id
    if not (_is_admin(access) or own_proposal):
        raise _forbidden("Puoi eliminare solo le tue proposte ancora in lavagna.")
    if item.status != ItemStatus.PROPOSAL:
        _audit_item(
            db,
            access,
            item,
            AuditAction.DELETE,
            _snapshot(item, ("title", "status", "estimated_cost_original")),
            None,
        )
    await db.execute(delete(TripItem).where(TripItem.id == item.id))
    await db.commit()


async def vote(db: AsyncSession, access: TripAccess, item_id: UUID, value: VoteValue) -> ItemOut:
    item = await _get_item(db, access, item_id)
    if item.status != ItemStatus.PROPOSAL:
        raise AppError(
            "ITEM_NOT_VOTABLE",
            "Si vota solo sulle proposte ancora in lavagna.",
            status.HTTP_409_CONFLICT,
        )
    statement = insert(ItemVote).values(item_id=item.id, user_id=access.user.id, vote=value)
    await db.execute(
        statement.on_conflict_do_update(
            index_elements=[ItemVote.item_id, ItemVote.user_id],
            set_={"vote": statement.excluded.vote, "updated_at": func.now()},
        )
    )
    await db.commit()
    return await _item_out(db, access, item)


async def confirm(db: AsyncSession, access: TripAccess, item_id: UUID) -> ItemOut:
    item = await _get_item(db, access, item_id)
    if item.status == ItemStatus.CONFIRMED:
        return await _item_out(db, access, item)
    if is_outside_trip_dates(item, access.trip):
        raise AppError(
            "ITEM_OUTSIDE_TRIP_DATES",
            "La tappa cade fuori dalle date del viaggio: spostala prima di confermarla.",
            status.HTTP_409_CONFLICT,
        )
    _audit_item(
        db,
        access,
        item,
        AuditAction.UPDATE,
        {"status": item.status},
        {"status": ItemStatus.CONFIRMED, "title": item.title},
    )
    item.status = ItemStatus.CONFIRMED
    await db.commit()
    await db.refresh(item)
    return await _item_out(db, access, item)


async def set_participation(
    db: AsyncSession, access: TripAccess, item_id: UUID, participating: bool
) -> ItemOut:
    item = await _get_item(db, access, item_id)
    statement = insert(ItemParticipant).values(
        item_id=item.id, user_id=access.user.id, is_participating=participating
    )
    await db.execute(
        statement.on_conflict_do_update(
            index_elements=[ItemParticipant.item_id, ItemParticipant.user_id],
            set_={"is_participating": statement.excluded.is_participating},
        )
    )
    await db.commit()
    return await _item_out(db, access, item)


async def flag_items_outside_dates(db: AsyncSession, trip: Trip, actor_id: UUID) -> int:
    """Dopo un cambio di date: le tappe confermate rimaste fuori vanno "Da riprogrammare".

    Nessuna tappa viene eliminata. Il chiamante conferma la transazione.
    """
    items = await db.scalars(
        select(TripItem).where(
            TripItem.trip_id == trip.id,
            TripItem.status == ItemStatus.CONFIRMED,
            TripItem.start_datetime.is_not(None),
        )
    )
    moved = 0
    for item in items:
        if is_outside_trip_dates(item, trip):
            audit_service.record(
                db,
                trip_id=trip.id,
                actor_id=actor_id,
                entity_type=AuditEntity.ITEM,
                entity_id=item.id,
                action=AuditAction.UPDATE,
                old={"status": item.status},
                new={"status": ItemStatus.NEEDS_RESCHEDULE, "title": item.title},
            )
            item.status = ItemStatus.NEEDS_RESCHEDULE
            moved += 1
    return moved

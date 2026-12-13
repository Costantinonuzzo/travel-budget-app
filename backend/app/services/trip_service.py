"""Viaggi, link di invito e membri.

Le funzioni gestiscono da sole commit e rollback (Unit of Work). Ogni modifica a
viaggio o membri scrive la sua voce di audit nella stessa transazione.
"""

import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import delete, exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import (
    AuditAction,
    AuditEntity,
    AuditLog,
    BudgetVisibility,
    Expense,
    ExpensePayer,
    ExpenseSplit,
    MemberRole,
    ParticipationStatus,
    Trip,
    TripMember,
    TripStatus,
    User,
)
from app.schemas.trip import (
    DATE_ORDER_MESSAGE,
    AuditLogOut,
    AuditLogPage,
    InviteInfo,
    InvitePreview,
    JoinRequest,
    LeaveResult,
    MemberOut,
    MemberSelfUpdate,
    TripCreate,
    TripDetail,
    TripSummary,
    TripUpdate,
)
from app.services import audit_service

DEFAULT_INVITE_DAYS = 14
INVITE_CODE_BYTES = 16  # 128 bit -> 22 caratteri base64url
ACTIVE_STATUSES = (ParticipationStatus.CONFIRMED, ParticipationStatus.MAYBE)
TRIP_AUDIT_FIELDS = (
    "title",
    "destination",
    "start_date",
    "end_date",
    "base_currency",
    "budget_visibility",
)


@dataclass(frozen=True, slots=True)
class TripAccess:
    """Viaggio e iscrizione dell'utente corrente, già verificati dalla dependency."""

    trip: Trip
    member: TripMember
    user: User


# ---------------------------------------------------------------------- errori


def trip_not_found() -> AppError:
    # Stessa risposta per viaggio inesistente e viaggio altrui (anti-enumeration)
    return AppError("RESOURCE_NOT_FOUND", "Viaggio non trovato.", status.HTTP_404_NOT_FOUND)


def _invite_not_found() -> AppError:
    return AppError("RESOURCE_NOT_FOUND", "Link di invito non valido.", status.HTTP_404_NOT_FOUND)


def _invite_expired() -> AppError:
    return AppError(
        "INVITE_EXPIRED",
        "Questo link di invito è scaduto: chiedi all'organizzatore di generarne uno nuovo.",
        status.HTTP_410_GONE,
    )


def _field_error(field: str, message: str) -> AppError:
    # Stesso formato degli errori di validazione Pydantic, così il client li mostra sul campo
    return AppError(
        "VALIDATION_ERROR",
        message,
        422,
        details={"fields": [{"loc": ["body", field], "msg": message, "type": "value_error"}]},
    )


# --------------------------------------------------------------------- helper


def _now() -> datetime:
    return datetime.now(UTC)


def _new_invite_code() -> str:
    return secrets.token_urlsafe(INVITE_CODE_BYTES)


def _snapshot(obj: object, fields: tuple[str, ...]) -> dict[str, Any]:
    return {field: getattr(obj, field) for field in fields}


def _member_count_subquery() -> Any:
    return (
        select(func.count())
        .where(
            TripMember.trip_id == Trip.id,
            TripMember.participation_status != ParticipationStatus.LEFT,
        )
        .correlate(Trip)
        .scalar_subquery()
    )


async def _member_count(db: AsyncSession, trip_id: UUID) -> int:
    count = await db.scalar(
        select(func.count()).where(
            TripMember.trip_id == trip_id,
            TripMember.participation_status != ParticipationStatus.LEFT,
        )
    )
    return int(count or 0)


async def _lock_trip(db: AsyncSession, trip_id: UUID) -> None:
    """Serializza le modifiche ai membri dello stesso viaggio (es. ultimo admin)."""
    await db.execute(select(Trip.id).where(Trip.id == trip_id).with_for_update())


async def _active_admin_count(db: AsyncSession, trip_id: UUID) -> int:
    count = await db.scalar(
        select(func.count()).where(
            TripMember.trip_id == trip_id,
            TripMember.role == MemberRole.ADMIN,
            TripMember.participation_status.in_(ACTIVE_STATUSES),
        )
    )
    return int(count or 0)


def _summary_fields(trip: Trip, member: TripMember, member_count: int) -> dict[str, Any]:
    return {
        "id": trip.id,
        "title": trip.title,
        "destination": trip.destination,
        "start_date": trip.start_date,
        "end_date": trip.end_date,
        "base_currency": trip.base_currency,
        "budget_visibility": trip.budget_visibility,
        "status": trip.status,
        "member_count": member_count,
        "my_role": member.role,
        "my_participation_status": member.participation_status,
    }


def _detail(trip: Trip, member: TripMember, member_count: int) -> TripDetail:
    invite = None
    if member.role == MemberRole.ADMIN:
        invite = InviteInfo(invite_code=trip.invite_code, invite_expires_at=trip.invite_expires_at)
    return TripDetail(
        **_summary_fields(trip, member, member_count),
        created_by=trip.created_by,
        created_at=trip.created_at,
        my_personal_budget_limit=member.personal_budget_limit,
        invite=invite,
    )


def _member_out(
    member: TripMember, display_name: str, *, viewer_id: UUID, budgets_public: bool
) -> MemberOut:
    show_budget = budgets_public or member.user_id == viewer_id
    return MemberOut(
        user_id=member.user_id,
        display_name=display_name,
        role=MemberRole(member.role),
        participation_status=ParticipationStatus(member.participation_status),
        joined_at=member.joined_at,
        personal_budget_limit=member.personal_budget_limit if show_budget else None,
    )


def _audit_member(
    db: AsyncSession,
    access_trip_id: UUID,
    actor_id: UUID,
    member_id: UUID,
    action: AuditAction,
    old: Mapping[str, Any] | None,
    new: Mapping[str, Any] | None,
) -> None:
    audit_service.record(
        db,
        trip_id=access_trip_id,
        actor_id=actor_id,
        entity_type=AuditEntity.MEMBER,
        entity_id=member_id,
        action=action,
        old=old,
        new=new,
    )


# ---------------------------------------------------------------------- viaggi


async def list_trips(db: AsyncSession, user: User) -> list[TripSummary]:
    rows = await db.execute(
        select(Trip, TripMember, _member_count_subquery())
        .join(TripMember, TripMember.trip_id == Trip.id)
        .where(
            TripMember.user_id == user.id,
            TripMember.participation_status != ParticipationStatus.LEFT,
        )
        .order_by(Trip.created_at.desc())
    )
    return [
        TripSummary(**_summary_fields(trip, member, int(count))) for trip, member, count in rows
    ]


async def create_trip(db: AsyncSession, user: User, data: TripCreate) -> TripDetail:
    trip = Trip(
        title=data.title,
        destination=data.destination,
        start_date=data.start_date,
        end_date=data.end_date,
        base_currency=data.base_currency or user.preferred_currency,
        budget_visibility=data.budget_visibility,
        status=TripStatus.PLANNING,
        invite_code=_new_invite_code(),
        invite_expires_at=_now() + timedelta(days=DEFAULT_INVITE_DAYS),
        created_by=user.id,
    )
    db.add(trip)
    await db.flush()

    member = TripMember(
        trip_id=trip.id,
        user_id=user.id,
        role=MemberRole.ADMIN,
        participation_status=ParticipationStatus.CONFIRMED,
        personal_budget_limit=data.personal_budget_limit,
        penny_allocation_count=0,
    )
    db.add(member)
    audit_service.record(
        db,
        trip_id=trip.id,
        actor_id=user.id,
        entity_type=AuditEntity.TRIP,
        entity_id=trip.id,
        action=AuditAction.CREATE,
        new=_snapshot(trip, TRIP_AUDIT_FIELDS),
    )
    _audit_member(
        db,
        trip.id,
        user.id,
        user.id,
        AuditAction.CREATE,
        None,
        {"role": member.role, "participation_status": member.participation_status},
    )
    await db.commit()
    return _detail(trip, member, member_count=1)


async def get_trip(db: AsyncSession, access: TripAccess) -> TripDetail:
    return _detail(access.trip, access.member, await _member_count(db, access.trip.id))


async def update_trip(db: AsyncSession, access: TripAccess, data: TripUpdate) -> TripDetail:
    trip = access.trip
    changes = data.model_dump(exclude_unset=True)

    start = changes.get("start_date", trip.start_date)
    end = changes.get("end_date", trip.end_date)
    if start is not None and end is not None and end < start:
        raise _field_error("end_date", DATE_ORDER_MESSAGE)

    changed = {field: value for field, value in changes.items() if getattr(trip, field) != value}
    if changed:
        old = _snapshot(trip, tuple(changed))
        for field, value in changed.items():
            setattr(trip, field, value)
        audit_service.record(
            db,
            trip_id=trip.id,
            actor_id=access.user.id,
            entity_type=AuditEntity.TRIP,
            entity_id=trip.id,
            action=AuditAction.UPDATE,
            old=old,
            new=changed,
        )
        if {"start_date", "end_date"} & changed.keys():
            # Import locale: item_service dipende da questo modulo (TripAccess)
            from app.services.item_service import flag_items_outside_dates

            await flag_items_outside_dates(db, trip, access.user.id)
        await db.commit()
    return await get_trip(db, access)


async def delete_trip(db: AsyncSession, access: TripAccess) -> None:
    # Senza spese l'eliminazione è definitiva (membri, schede e storico in cascata).
    # Con spese attive no: i conti del gruppo non possono sparire per mano di uno solo
    has_expenses = await db.scalar(
        select(exists().where(Expense.trip_id == access.trip.id, Expense.deleted_at.is_(None)))
    )
    if has_expenses:
        raise AppError(
            "TRIP_HAS_EXPENSES",
            "Il viaggio ha spese registrate: eliminale prima, oppure lascia il viaggio così "
            "com'è per tenere i conti del gruppo.",
            status.HTTP_409_CONFLICT,
        )
    await db.execute(delete(Trip).where(Trip.id == access.trip.id))
    await db.commit()


# --------------------------------------------------------------------- inviti


async def regenerate_invite(db: AsyncSession, access: TripAccess, days: int) -> InviteInfo:
    trip = access.trip
    old_expiry = trip.invite_expires_at
    trip.invite_code = _new_invite_code()
    trip.invite_expires_at = _now() + timedelta(days=days)
    # Il codice è un segreto: nello storico finisce solo il fatto che è stato rigenerato
    audit_service.record(
        db,
        trip_id=trip.id,
        actor_id=access.user.id,
        entity_type=AuditEntity.TRIP,
        entity_id=trip.id,
        action=AuditAction.UPDATE,
        old={"invite_expires_at": old_expiry},
        new={"invite_expires_at": trip.invite_expires_at, "invite_regenerated": True},
    )
    await db.commit()
    return InviteInfo(invite_code=trip.invite_code, invite_expires_at=trip.invite_expires_at)


async def _trip_by_invite(db: AsyncSession, code: str, *, lock: bool = False) -> Trip:
    query = select(Trip).where(Trip.invite_code == code)
    if lock:
        query = query.with_for_update()
    trip = await db.scalar(query)
    if trip is None:
        raise _invite_not_found()
    if trip.invite_expires_at <= _now():
        raise _invite_expired()
    return trip


async def _membership(db: AsyncSession, trip_id: UUID, user_id: UUID) -> TripMember | None:
    return await db.scalar(
        select(TripMember)
        .where(TripMember.trip_id == trip_id, TripMember.user_id == user_id)
        .execution_options(populate_existing=True)
    )


async def preview_invite(db: AsyncSession, code: str, viewer: User | None) -> InvitePreview:
    trip = await _trip_by_invite(db, code)
    organizer_name = await db.scalar(select(User.display_name).where(User.id == trip.created_by))

    member_trip_id = None
    if viewer is not None:
        member = await _membership(db, trip.id, viewer.id)
        if member is not None and member.participation_status != ParticipationStatus.LEFT:
            member_trip_id = trip.id

    return InvitePreview(
        title=trip.title,
        destination=trip.destination,
        start_date=trip.start_date,
        end_date=trip.end_date,
        base_currency=trip.base_currency,
        organizer_name=organizer_name or "",
        member_count=await _member_count(db, trip.id),
        member_trip_id=member_trip_id,
    )


async def join_trip(
    db: AsyncSession, code: str, user: User, data: JoinRequest
) -> tuple[TripDetail, bool]:
    """Ritorna il viaggio e True se l'utente è appena entrato (False se era già membro)."""
    trip = await _trip_by_invite(db, code, lock=True)
    member = await _membership(db, trip.id, user.id)

    if member is not None and member.participation_status != ParticipationStatus.LEFT:
        await db.commit()  # nessuna modifica: chiude la transazione e rilascia il lock
        return _detail(trip, member, await _member_count(db, trip.id)), False

    new_values = {"role": MemberRole.EDITOR, "participation_status": data.participation_status}
    if member is None:
        member = TripMember(
            trip_id=trip.id,
            user_id=user.id,
            role=MemberRole.EDITOR,
            participation_status=data.participation_status,
            personal_budget_limit=data.personal_budget_limit,
            penny_allocation_count=0,
        )
        db.add(member)
        _audit_member(db, trip.id, user.id, user.id, AuditAction.CREATE, None, new_values)
    else:
        # Rientro dopo un'uscita: torna come EDITOR e in coda per la penny allocation
        old = {"role": member.role, "participation_status": member.participation_status}
        member.role = MemberRole.EDITOR
        member.participation_status = data.participation_status
        member.personal_budget_limit = data.personal_budget_limit
        member.joined_at = _now()
        _audit_member(db, trip.id, user.id, user.id, AuditAction.UPDATE, old, new_values)

    await db.flush()
    count = await _member_count(db, trip.id)
    await db.commit()
    return _detail(trip, member, count), True


# ---------------------------------------------------------------------- membri


async def list_members(db: AsyncSession, access: TripAccess) -> list[MemberOut]:
    rows = await db.execute(
        select(TripMember, User.display_name)
        .join(User, User.id == TripMember.user_id)
        .where(
            TripMember.trip_id == access.trip.id,
            TripMember.participation_status != ParticipationStatus.LEFT,
        )
        .order_by(TripMember.joined_at, User.display_name)
    )
    budgets_public = access.trip.budget_visibility == BudgetVisibility.PUBLIC
    return [
        _member_out(member, name, viewer_id=access.user.id, budgets_public=budgets_public)
        for member, name in rows
    ]


async def update_my_membership(
    db: AsyncSession, access: TripAccess, data: MemberSelfUpdate
) -> MemberOut:
    member = access.member
    if member.participation_status not in ACTIVE_STATUSES:
        raise AppError(
            "MEMBER_NOT_ACTIVE",
            "Non puoi modificare la partecipazione dopo esserti ritirato dal viaggio.",
            status.HTTP_409_CONFLICT,
        )

    changes = data.model_dump(exclude_unset=True)
    new_status = changes.get("participation_status")
    if new_status is not None and new_status != member.participation_status:
        # Solo il cambio di stato va nello storico: il budget è privato
        _audit_member(
            db,
            access.trip.id,
            access.user.id,
            member.user_id,
            AuditAction.UPDATE,
            {"participation_status": member.participation_status},
            {"participation_status": new_status},
        )
        member.participation_status = new_status
    if "personal_budget_limit" in changes:
        budget: Decimal | None = changes["personal_budget_limit"]
        member.personal_budget_limit = budget
    await db.commit()
    return _member_out(
        member, access.user.display_name, viewer_id=access.user.id, budgets_public=False
    )


def _last_admin(message: str) -> AppError:
    return AppError("LAST_ADMIN", message, status.HTTP_409_CONFLICT)


async def change_role(
    db: AsyncSession, access: TripAccess, user_id: UUID, role: MemberRole
) -> MemberOut:
    trip = access.trip
    await _lock_trip(db, trip.id)
    member = await _membership(db, trip.id, user_id)
    if member is None or member.participation_status == ParticipationStatus.LEFT:
        raise AppError("RESOURCE_NOT_FOUND", "Membro non trovato.", status.HTTP_404_NOT_FOUND)

    if member.role != role:
        if member.role == MemberRole.ADMIN and await _active_admin_count(db, trip.id) <= 1:
            raise _last_admin("Il viaggio deve avere almeno un admin: nomina prima un altro admin.")
        _audit_member(
            db,
            trip.id,
            access.user.id,
            member.user_id,
            AuditAction.UPDATE,
            {"role": member.role},
            {"role": role},
        )
        member.role = role
    await db.commit()

    display_name = await db.scalar(select(User.display_name).where(User.id == user_id))
    return _member_out(
        member,
        display_name or "",
        viewer_id=access.user.id,
        budgets_public=trip.budget_visibility == BudgetVisibility.PUBLIC,
    )


async def leave_trip(db: AsyncSession, access: TripAccess) -> LeaveResult:
    trip = access.trip
    await _lock_trip(db, trip.id)
    member = await _membership(db, trip.id, access.user.id)
    if member is None or member.participation_status == ParticipationStatus.LEFT:
        raise trip_not_found()

    if member.role == MemberRole.ADMIN and await _active_admin_count(db, trip.id) <= 1:
        others = await _member_count(db, trip.id) - 1
        if others > 0:
            raise _last_admin("Sei l'unico admin: nomina un altro admin prima di uscire.")
        raise _last_admin("Sei l'unico partecipante: se non ti serve più, elimina il viaggio.")

    # Chi compare in qualche spesa resta nei conti come WITHDRAWN_OPEN_BALANCE, con il
    # saldo ancora aperto; chi non ha mai speso nulla esce del tutto (LEFT)
    open_balance = await _open_balance(db, trip.id, member.user_id)
    new_status = (
        ParticipationStatus.LEFT
        if open_balance is None
        else ParticipationStatus.WITHDRAWN_OPEN_BALANCE
    )
    _audit_member(
        db,
        trip.id,
        access.user.id,
        member.user_id,
        AuditAction.UPDATE,
        {"participation_status": member.participation_status},
        {"participation_status": new_status},
    )
    member.participation_status = new_status
    member.personal_budget_limit = None
    await db.commit()
    return LeaveResult(
        participation_status=new_status, open_balance=open_balance or Decimal("0.00")
    )


async def _open_balance(db: AsyncSession, trip_id: UUID, user_id: UUID) -> Decimal | None:
    """Pagato meno dovuto sulle spese attive; None se la persona non compare in nessuna."""
    active = (Expense.trip_id == trip_id, Expense.deleted_at.is_(None))
    paid_rows = (
        await db.execute(
            select(func.count(), func.coalesce(func.sum(ExpensePayer.amount_paid_base), 0))
            .join(Expense, Expense.id == ExpensePayer.expense_id)
            .where(ExpensePayer.user_id == user_id, *active)
        )
    ).one()
    owed_rows = (
        await db.execute(
            select(func.count(), func.coalesce(func.sum(ExpenseSplit.amount_owed_base), 0))
            .join(Expense, Expense.id == ExpenseSplit.expense_id)
            .where(ExpenseSplit.user_id == user_id, *active)
        )
    ).one()
    paid_count, paid = paid_rows
    owed_count, owed = owed_rows
    if paid_count == 0 and owed_count == 0:
        return None
    return Decimal(paid) - Decimal(owed)


# ---------------------------------------------------------------------- storico


async def list_audit_logs(
    db: AsyncSession,
    access: TripAccess,
    *,
    limit: int,
    before: int | None,
    entity_type: AuditEntity | None,
) -> AuditLogPage:
    query = (
        select(AuditLog, User.display_name)
        .join(User, User.id == AuditLog.actor_id)
        .where(AuditLog.trip_id == access.trip.id)
        .order_by(AuditLog.id.desc())
        .limit(limit + 1)
    )
    if before is not None:
        query = query.where(AuditLog.id < before)
    if entity_type is not None:
        query = query.where(AuditLog.entity_type == entity_type)

    rows = (await db.execute(query)).all()
    items = [
        AuditLogOut(
            id=log.id,
            entity_type=AuditEntity(log.entity_type),
            entity_id=log.entity_id,
            action=AuditAction(log.action),
            actor_id=log.actor_id,
            actor_name=name,
            old_values=log.old_values,
            new_values=log.new_values,
            created_at=log.created_at,
        )
        for log, name in rows[:limit]
    ]
    next_before = items[-1].id if len(rows) > limit else None
    return AuditLogPage(items=items, next_before=next_before)

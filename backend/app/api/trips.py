from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Query, status

from app.api.deps import CurrentUser, DbSession, TripAdmin, TripParticipant, TripViewer
from app.models import AuditEntity
from app.schemas.trip import (
    AuditLogPage,
    InviteInfo,
    InviteRegenerate,
    LeaveResult,
    MemberOut,
    MemberRoleUpdate,
    MemberSelfUpdate,
    TripCreate,
    TripDetail,
    TripSummary,
    TripUpdate,
)
from app.services import trip_service

router = APIRouter(prefix="/trips", tags=["Viaggi e membri"])


@router.get("", summary="I miei viaggi")
async def list_trips(db: DbSession, user: CurrentUser) -> list[TripSummary]:
    return await trip_service.list_trips(db, user)


@router.post("", status_code=status.HTTP_201_CREATED, summary="Crea un viaggio")
async def create_trip(data: TripCreate, db: DbSession, user: CurrentUser) -> TripDetail:
    return await trip_service.create_trip(db, user, data)


@router.get("/{trip_id}", summary="Dettagli del viaggio")
async def read_trip(access: TripViewer, db: DbSession) -> TripDetail:
    return await trip_service.get_trip(db, access)


@router.patch("/{trip_id}", summary="Modifica titolo, destinazione, date o visibilità budget")
async def update_trip(data: TripUpdate, access: TripAdmin, db: DbSession) -> TripDetail:
    return await trip_service.update_trip(db, access, data)


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Elimina il viaggio")
async def delete_trip(access: TripAdmin, db: DbSession) -> None:
    await trip_service.delete_trip(db, access)


@router.post("/{trip_id}/invite/regenerate", summary="Genera un nuovo link di invito")
async def regenerate_invite(
    access: TripAdmin,
    db: DbSession,
    data: Annotated[InviteRegenerate | None, Body()] = None,
) -> InviteInfo:
    days = (data or InviteRegenerate()).expires_in_days
    return await trip_service.regenerate_invite(db, access, days)


@router.get("/{trip_id}/members", summary="Membri del viaggio")
async def list_members(access: TripParticipant, db: DbSession) -> list[MemberOut]:
    return await trip_service.list_members(db, access)


@router.patch("/{trip_id}/members/me", summary="Aggiorna stato di partecipazione o budget")
async def update_my_membership(
    data: MemberSelfUpdate, access: TripParticipant, db: DbSession
) -> MemberOut:
    return await trip_service.update_my_membership(db, access, data)


@router.post("/{trip_id}/members/me/leave", summary="Esci dal viaggio")
async def leave_trip(access: TripViewer, db: DbSession) -> LeaveResult:
    return await trip_service.leave_trip(db, access)


@router.patch("/{trip_id}/members/{user_id}", summary="Cambia il ruolo di un membro")
async def change_role(
    user_id: UUID, data: MemberRoleUpdate, access: TripAdmin, db: DbSession
) -> MemberOut:
    return await trip_service.change_role(db, access, user_id, data.role)


@router.get("/{trip_id}/audit-logs", summary="Storico attività del viaggio")
async def list_audit_logs(
    access: TripParticipant,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    before: Annotated[int | None, Query(ge=1)] = None,
    entity_type: AuditEntity | None = None,
) -> AuditLogPage:
    return await trip_service.list_audit_logs(
        db, access, limit=limit, before=before, entity_type=entity_type
    )

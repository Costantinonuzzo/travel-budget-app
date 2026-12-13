from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from app.api.deps import DbSession, TripAdmin, TripParticipant, TripViewer
from app.core.exceptions import AppError
from app.models import ItemStatus
from app.schemas.item import ItemCreate, ItemOut, ItemUpdate, ParticipationRequest, VoteRequest
from app.services import item_service

router = APIRouter(prefix="/trips/{trip_id}/items", tags=["Proposte e itinerario"])


def _parse_statuses(raw: str | None) -> frozenset[ItemStatus] | None:
    if raw is None or not raw.strip():
        return None
    try:
        return frozenset(ItemStatus(part.strip()) for part in raw.split(",") if part.strip())
    except ValueError:
        allowed = ", ".join(item.value for item in ItemStatus)
        message = f"Stato non valido. Valori ammessi: {allowed}."
        raise AppError(
            "VALIDATION_ERROR",
            message,
            422,
            details={"fields": [{"loc": ["query", "status"], "msg": message, "type": "enum"}]},
        ) from None


@router.get("", summary="Schede del viaggio (lavagna e itinerario)")
async def list_items(
    access: TripViewer,
    db: DbSession,
    status_filter: Annotated[
        str | None,
        Query(
            alias="status",
            description="Stati separati da virgola, ad esempio PROPOSAL,CONFIRMED",
            max_length=100,
        ),
    ] = None,
) -> list[ItemOut]:
    return await item_service.list_items(db, access, _parse_statuses(status_filter))


@router.post("", status_code=status.HTTP_201_CREATED, summary="Aggiungi una proposta")
async def create_item(data: ItemCreate, access: TripParticipant, db: DbSession) -> ItemOut:
    return await item_service.create_item(db, access, data)


@router.patch("/{item_id}", summary="Modifica una scheda")
async def update_item(
    item_id: UUID, data: ItemUpdate, access: TripParticipant, db: DbSession
) -> ItemOut:
    return await item_service.update_item(db, access, item_id, data)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Elimina una scheda")
async def delete_item(item_id: UUID, access: TripParticipant, db: DbSession) -> None:
    await item_service.delete_item(db, access, item_id)


@router.put("/{item_id}/vote", summary="Vota una proposta")
async def vote_item(
    item_id: UUID, data: VoteRequest, access: TripParticipant, db: DbSession
) -> ItemOut:
    return await item_service.vote(db, access, item_id, data.vote)


@router.post("/{item_id}/confirm", summary="Conferma la proposta nell'itinerario")
async def confirm_item(item_id: UUID, access: TripAdmin, db: DbSession) -> ItemOut:
    return await item_service.confirm(db, access, item_id)


@router.put("/{item_id}/participation", summary="Partecipo o non partecipo a questa tappa")
async def set_participation(
    item_id: UUID, data: ParticipationRequest, access: TripParticipant, db: DbSession
) -> ItemOut:
    return await item_service.set_participation(db, access, item_id, data.is_participating)

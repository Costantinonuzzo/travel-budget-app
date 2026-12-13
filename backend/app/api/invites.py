from typing import Annotated

from fastapi import APIRouter, Path, Request, Response, status

from app.api.deps import CurrentUser, DbSession, OptionalUser
from app.core.rate_limit import client_ip, invite_per_ip
from app.schemas.trip import InvitePreview, JoinRequest, TripDetail
from app.services import trip_service

router = APIRouter(prefix="/invites", tags=["Inviti"])

InviteCode = Annotated[str, Path(min_length=1, max_length=64)]


@router.get("/{invite_code}", summary="Anteprima pubblica del viaggio")
async def preview_invite(
    invite_code: InviteCode, request: Request, db: DbSession, viewer: OptionalUser
) -> InvitePreview:
    invite_per_ip.hit(client_ip(request))
    return await trip_service.preview_invite(db, invite_code, viewer)


@router.post(
    "/{invite_code}/join",
    status_code=status.HTTP_201_CREATED,
    summary="Entra nel viaggio",
    responses={200: {"description": "Eri già membro: nessuna modifica"}},
)
async def join_trip(
    invite_code: InviteCode,
    request: Request,
    response: Response,
    db: DbSession,
    user: CurrentUser,
    data: JoinRequest | None = None,
) -> TripDetail:
    invite_per_ip.hit(client_ip(request))
    detail, joined = await trip_service.join_trip(db, invite_code, user, data or JoinRequest())
    if not joined:
        response.status_code = status.HTTP_200_OK
    return detail

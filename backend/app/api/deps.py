from collections.abc import Awaitable, Callable
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.security import InvalidTokenError, decode_access_token
from app.models import MemberRole, ParticipationStatus, Trip, TripMember, User
from app.services.trip_service import TripAccess, trip_not_found

DbSession = Annotated[AsyncSession, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False, description="Access token JWT")


def _unauthorized() -> AppError:
    return AppError(
        "UNAUTHORIZED",
        "Autenticazione richiesta o token non valido.",
        status.HTTP_401_UNAUTHORIZED,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise _unauthorized()
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = UUID(str(payload["sub"]))
    except (InvalidTokenError, ValueError) as exc:
        raise _unauthorized() from exc

    user = await db.get(User, user_id)
    if user is None:
        raise _unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_trusted_origin(request: Request) -> None:
    """Protezione CSRF per gli endpoint che usano il cookie di refresh.

    Oltre a SameSite=Lax, accettiamo la richiesta solo se l'header Origin è tra le
    origini consentite. I browser lo inviano sempre nelle richieste POST via fetch.
    """
    origin = request.headers.get("origin")
    if origin is None or origin not in settings.trusted_origins:
        raise AppError(
            "CSRF_ORIGIN_REJECTED",
            "Origine della richiesta non consentita.",
            status.HTTP_403_FORBIDDEN,
        )


TrustedOrigin = Depends(require_trusted_origin)


async def get_optional_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User | None:
    """Per gli endpoint pubblici che si arricchiscono se l'utente è autenticato."""
    if credentials is None:
        return None
    try:
        return await get_current_user(db, credentials)
    except AppError:
        return None


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


# ------------------------------------------------------------ accesso ai viaggi


def _require_trip_role(*roles: MemberRole) -> Callable[..., Awaitable[TripAccess]]:
    async def dependency(trip_id: UUID, db: DbSession, user: CurrentUser) -> TripAccess:
        row = (
            await db.execute(
                select(Trip, TripMember)
                .join(TripMember, TripMember.trip_id == Trip.id)
                .where(
                    Trip.id == trip_id,
                    TripMember.user_id == user.id,
                    TripMember.participation_status != ParticipationStatus.LEFT,
                )
            )
        ).one_or_none()
        if row is None:
            raise trip_not_found()
        trip, member = row
        if member.role not in roles:
            raise AppError(
                "FORBIDDEN_ROLE",
                "Il tuo ruolo nel viaggio non consente questa operazione.",
                status.HTTP_403_FORBIDDEN,
            )
        return TripAccess(trip=trip, member=member, user=user)

    return dependency


# Livelli della matrice permessi (specifica API §1.1)
TripViewer = Annotated[
    TripAccess,
    Depends(_require_trip_role(MemberRole.ADMIN, MemberRole.EDITOR, MemberRole.VIEWER)),
]
TripParticipant = Annotated[
    TripAccess, Depends(_require_trip_role(MemberRole.ADMIN, MemberRole.EDITOR))
]
TripAdmin = Annotated[TripAccess, Depends(_require_trip_role(MemberRole.ADMIN))]

"""Logica di autenticazione: registrazione, login, rotazione e revoca dei refresh token.

Le funzioni gestiscono da sole commit e rollback (Unit of Work).
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.security import (
    IssuedRefreshToken,
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    password_hasher,
)
from app.models import RefreshToken, User
from app.schemas.auth import LoginRequest, RegisterRequest

logger = logging.getLogger(__name__)

USER_AGENT_MAX_LENGTH = 255


@dataclass(frozen=True, slots=True)
class AuthSession:
    user: User
    access_token: str
    refresh: IssuedRefreshToken


def invalid_credentials() -> AppError:
    # Stesso messaggio per email inesistente e password errata (niente enumerazione utenti)
    return AppError(
        "INVALID_CREDENTIALS", "Email o password non corretti.", status.HTTP_401_UNAUTHORIZED
    )


def invalid_refresh_token() -> AppError:
    return AppError(
        "REFRESH_TOKEN_INVALID",
        "Sessione scaduta o non valida: accedi di nuovo.",
        status.HTTP_401_UNAUTHORIZED,
    )


@cache
def _dummy_password_hash() -> str:
    """Hash fittizio: verificarlo quando l'utente non esiste rende i tempi simili."""
    return hash_password("dummy-password-for-constant-time-checks")


def _trim_user_agent(user_agent: str | None) -> str | None:
    return user_agent[:USER_AGENT_MAX_LENGTH] if user_agent else None


async def _issue_session(
    db: AsyncSession, user: User, family_id: uuid.UUID, user_agent: str | None
) -> tuple[IssuedRefreshToken, RefreshToken]:
    issued = generate_refresh_token()
    row = RefreshToken(
        user_id=user.id,
        family_id=family_id,
        token_hash=issued.token_hash,
        expires_at=issued.expires_at,
        user_agent=_trim_user_agent(user_agent),
    )
    db.add(row)
    await db.flush()
    return issued, row


async def register(db: AsyncSession, data: RegisterRequest, user_agent: str | None) -> AuthSession:
    existing = await db.scalar(select(User.id).where(User.email == data.email))
    if existing is not None:
        raise AppError(
            "EMAIL_ALREADY_REGISTERED",
            "Esiste già un account con questa email.",
            status.HTTP_409_CONFLICT,
        )

    user = User(
        email=data.email,
        display_name=data.display_name,
        password_hash=hash_password(data.password),
        preferred_currency=data.preferred_currency,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:  # registrazione concorrente con la stessa email
        await db.rollback()
        raise AppError(
            "EMAIL_ALREADY_REGISTERED",
            "Esiste già un account con questa email.",
            status.HTTP_409_CONFLICT,
        ) from exc

    issued, _ = await _issue_session(db, user, uuid.uuid4(), user_agent)
    await db.commit()
    logger.info("Utente registrato", extra={"user_id": str(user.id)})
    return AuthSession(user, create_access_token(str(user.id)), issued)


async def login(db: AsyncSession, data: LoginRequest, user_agent: str | None) -> AuthSession:
    user = await db.scalar(select(User).where(User.email == data.email))
    if user is None or user.password_hash is None:
        password_hasher.verify(data.password, _dummy_password_hash())
        logger.info("Login fallito", extra={"reason": "unknown_user"})
        raise invalid_credentials()

    valid, updated_hash = password_hasher.verify_and_update(data.password, user.password_hash)
    if not valid:
        logger.info("Login fallito", extra={"user_id": str(user.id), "reason": "bad_password"})
        raise invalid_credentials()
    if updated_hash is not None:  # parametri Argon2 aggiornati: si salva il nuovo hash
        user.password_hash = updated_hash

    issued, _ = await _issue_session(db, user, uuid.uuid4(), user_agent)
    await db.commit()
    logger.info("Login riuscito", extra={"user_id": str(user.id)})
    return AuthSession(user, create_access_token(str(user.id)), issued)


async def _revoke_family(db: AsyncSession, family_id: uuid.UUID, now: datetime) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )


async def rotate_refresh_token(
    db: AsyncSession, raw_token: str | None, user_agent: str | None
) -> AuthSession:
    if not raw_token:
        raise invalid_refresh_token()

    now = datetime.now(UTC)
    current = await db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw_token))
        .with_for_update()
    )
    if current is None:
        raise invalid_refresh_token()

    if current.revoked_at is not None:
        grace = timedelta(seconds=settings.refresh_reuse_grace_seconds)
        recently_rotated = current.replaced_by is not None and now - current.revoked_at <= grace
        if recently_rotated:
            # Probabile corsa tra due schede: l'altra ha già il cookie nuovo.
            logger.info("Refresh concorrente", extra={"family_id": str(current.family_id)})
        else:
            await _revoke_family(db, current.family_id, now)
            await db.commit()
            logger.warning(
                "Riuso di refresh token revocato: sessione revocata",
                extra={"user_id": str(current.user_id), "family_id": str(current.family_id)},
            )
        raise invalid_refresh_token()

    if current.expires_at <= now:
        raise invalid_refresh_token()

    user = await db.get(User, current.user_id)
    if user is None:
        raise invalid_refresh_token()

    issued, new_row = await _issue_session(db, user, current.family_id, user_agent)
    current.revoked_at = now
    current.replaced_by = new_row.id
    await db.commit()
    return AuthSession(user, create_access_token(str(user.id)), issued)


async def logout(db: AsyncSession, raw_token: str | None) -> None:
    if not raw_token:
        return
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == hash_refresh_token(raw_token),
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )
    await db.commit()


async def logout_all(db: AsyncSession, user: User) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await db.commit()
    logger.info("Logout da tutti i dispositivi", extra={"user_id": str(user.id)})

"""Hashing password, access token JWT e refresh token opachi.

- Access token: JWT firmato, breve durata, verificato su type/iss/aud/exp.
- Refresh token: stringa casuale opaca (non JWT). Al client va solo nel cookie
  HttpOnly; nel database si salva esclusivamente il suo hash SHA-256.
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

ACCESS_TOKEN_TYPE: Literal["access"] = "access"  # noqa: S105 (tipo di token, non un segreto)
REFRESH_TOKEN_BYTES = 32

# Argon2id con parametri raccomandati da pwdlib
password_hasher = PasswordHash.recommended()


class InvalidTokenError(Exception):
    """Token mancante, scaduto, manomesso o di tipo errato."""


def hash_password(plain_password: str) -> str:
    return password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hasher.verify(plain_password, hashed_password)


def create_access_token(user_id: str, *, now: datetime | None = None) -> str:
    issued_at = now or datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": user_id,
        "type": ACCESS_TOKEN_TYPE,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": issued_at,
        "exp": issued_at + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decodifica e valida un access token. Solleva InvalidTokenError se non valido."""
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["sub", "type", "iss", "aud", "iat", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(str(exc)) from exc

    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise InvalidTokenError("Tipo di token non valido")
    return payload


@dataclass(frozen=True, slots=True)
class IssuedRefreshToken:
    token: str  # valore in chiaro: va SOLO nel cookie, mai nel DB né nei log
    token_hash: str  # SHA-256 esadecimale da salvare in refresh_tokens.token_hash
    expires_at: datetime


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_refresh_token(*, now: datetime | None = None) -> IssuedRefreshToken:
    token = secrets.token_urlsafe(REFRESH_TOKEN_BYTES)
    issued_at = now or datetime.now(UTC)
    return IssuedRefreshToken(
        token=token,
        token_hash=hash_refresh_token(token),
        expires_at=issued_at + timedelta(days=settings.refresh_token_expire_days),
    )


def generate_invite_code() -> str:
    """Codice invito casuale a 128 bit (22 caratteri base64url)."""
    return secrets.token_urlsafe(16)

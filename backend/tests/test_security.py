from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    generate_invite_code,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def test_password_hash_roundtrip_uses_argon2id() -> None:
    hashed = hash_password("Password-Sicura-123")
    assert hashed.startswith("$argon2id$")
    assert verify_password("Password-Sicura-123", hashed)
    assert not verify_password("password-sbagliata", hashed)


def test_access_token_roundtrip() -> None:
    payload = decode_access_token(create_access_token("user-123"))
    assert payload["sub"] == "user-123"
    assert payload["type"] == "access"


def _forge(**claims: object) -> str:
    now = datetime.now(UTC)
    base: dict[str, object] = {
        "sub": "user-123",
        "type": "access",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    return jwt.encode({**base, **claims}, settings.jwt_secret_key, algorithm="HS256")


@pytest.mark.parametrize(
    "claims",
    [
        {"type": "refresh"},
        {"aud": "un-altro-client"},
        {"iss": "un-altro-servizio"},
        {"exp": datetime.now(UTC) - timedelta(seconds=1)},
    ],
)
def test_access_token_with_wrong_claims_is_rejected(claims: dict[str, object]) -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token(_forge(**claims))


def test_token_signed_with_other_key_is_rejected() -> None:
    token = jwt.encode({"sub": "x", "type": "access"}, "k" * 64, algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        decode_access_token(token)


def test_unsigned_token_is_rejected() -> None:
    token = jwt.encode({"sub": "x", "type": "access"}, None, algorithm="none")
    with pytest.raises(InvalidTokenError):
        decode_access_token(token)


def test_refresh_token_is_opaque_and_only_its_hash_is_stored() -> None:
    issued = generate_refresh_token()
    assert len(issued.token) >= 43  # 32 byte in base64url
    assert issued.token_hash == hash_refresh_token(issued.token)
    assert len(issued.token_hash) == 64
    assert issued.token not in issued.token_hash
    assert issued.expires_at > datetime.now(UTC) + timedelta(days=13)


def test_invite_codes_are_random_and_fit_the_column() -> None:
    codes = {generate_invite_code() for _ in range(100)}
    assert len(codes) == 100
    assert all(len(c) <= 32 for c in codes)

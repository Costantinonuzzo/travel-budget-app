from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    ValidationInfo,
    field_validator,
)

from app.core.passwords import MAX_LENGTH, password_problems
from app.schemas.user import CurrencyCode, DisplayName, UserOut


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(max_length=MAX_LENGTH)
    display_name: DisplayName
    preferred_currency: CurrencyCode = "EUR"

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("password")
    @classmethod
    def _check_password(cls, value: str, info: ValidationInfo) -> str:
        # "email" è dichiarato prima, quindi è già validato (se valido) in info.data
        problems = password_problems(value, info.data.get("email"))
        if problems:
            raise ValueError(" ".join(problems))
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=MAX_LENGTH)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (tipo OAuth2, non un segreto)
    expires_in: int = Field(description="Durata dell'access token in secondi")
    user: UserOut

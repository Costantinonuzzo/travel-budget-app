"""Registro dei modelli: importare qui ogni nuovo modulo perché Alembic lo veda."""

from app.models.base import Base
from app.models.refresh_token import RefreshToken
from app.models.user import User

__all__ = ["Base", "RefreshToken", "User"]

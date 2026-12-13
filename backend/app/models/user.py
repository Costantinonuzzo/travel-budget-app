from sqlalchemy import CHAR, CheckConstraint, String, Text, text
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class User(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("char_length(email) <= 255", name="email_length"),)

    # CITEXT: Mario@x.it e mario@x.it sono la stessa email per UNIQUE e per le ricerche
    email: Mapped[str] = mapped_column(CITEXT, unique=True)
    display_name: Mapped[str] = mapped_column(String(100))
    # NULL riservato a futuri accessi senza password (es. "Accedi con Google")
    password_hash: Mapped[str | None] = mapped_column(Text)
    preferred_currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'EUR'"))

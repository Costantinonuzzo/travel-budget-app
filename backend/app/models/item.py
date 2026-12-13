from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class ItemCategory(StrEnum):
    TRANSPORT = "TRANSPORT"
    ACCOMMODATION = "ACCOMMODATION"
    ACTIVITY = "ACTIVITY"
    FOOD = "FOOD"
    OTHER = "OTHER"


class ItemStatus(StrEnum):
    PROPOSAL = "PROPOSAL"
    CONFIRMED = "CONFIRMED"
    NEEDS_RESCHEDULE = "NEEDS_RESCHEDULE"


class PricingMode(StrEnum):
    TOTAL_SHARED = "TOTAL_SHARED"  # prezzo totale da dividere tra chi partecipa
    FIXED_PER_PERSON = "FIXED_PER_PERSON"  # prezzo fisso a testa


class VoteValue(StrEnum):
    APPROVE = "APPROVE"
    NEUTRAL = "NEUTRAL"
    OPPOSE = "OPPOSE"


def _in_check(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(v.value) for v in values)})"


class TripItem(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Proposta in lavagna, tappa confermata o tappa da riprogrammare (stessa tabella)."""

    __tablename__ = "trip_items"
    __table_args__ = (
        CheckConstraint(_in_check("category", ItemCategory), name="category"),
        CheckConstraint(_in_check("status", ItemStatus), name="status"),
        CheckConstraint(_in_check("pricing_mode", PricingMode), name="pricing_mode"),
        CheckConstraint("estimated_cost_original >= 0", name="estimated_cost_non_negative"),
        CheckConstraint(
            "end_datetime IS NULL OR start_datetime IS NULL OR end_datetime >= start_datetime",
            name="datetime_order",
        ),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_range"),
        # Lavagna proposte vs itinerario confermato
        Index("ix_trip_items_trip_id_status", "trip_id", "status"),
    )

    trip_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE")
    )
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(30), server_default=text(f"'{ItemStatus.PROPOSAL}'"))
    pricing_mode: Mapped[str] = mapped_column(
        String(20), server_default=text(f"'{PricingMode.TOTAL_SHARED}'")
    )
    estimated_cost_original: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), server_default=text("0")
    )
    original_currency: Mapped[str] = mapped_column(CHAR(3))
    external_url: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    location_name: Mapped[str | None] = mapped_column(String(200))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    is_multi_day: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    # Orari "da orologio" della destinazione, scambiati come ISO 8601 con Z (vedi spec API)
    start_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ItemVote(Base):
    __tablename__ = "item_votes"
    __table_args__ = (CheckConstraint(_in_check("vote", VoteValue), name="vote"),)

    item_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("trip_items.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True
    )
    vote: Mapped[str] = mapped_column(String(20))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ItemParticipant(Base):
    """Eccezioni alla partecipazione: di default ogni membro partecipa a ogni tappa."""

    __tablename__ = "item_participants"

    item_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("trip_items.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True
    )
    is_participating: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))

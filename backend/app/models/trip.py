from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class BudgetVisibility(StrEnum):
    PRIVATE = "PRIVATE"
    PUBLIC = "PUBLIC"


class TripStatus(StrEnum):
    PLANNING = "PLANNING"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    ARCHIVED = "ARCHIVED"


class MemberRole(StrEnum):
    ADMIN = "ADMIN"
    EDITOR = "EDITOR"
    VIEWER = "VIEWER"


class ParticipationStatus(StrEnum):
    CONFIRMED = "CONFIRMED"
    MAYBE = "MAYBE"
    WITHDRAWN_OPEN_BALANCE = "WITHDRAWN_OPEN_BALANCE"
    LEFT = "LEFT"


def _in_check(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(v.value) for v in values)})"


class Trip(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    __tablename__ = "trips"
    __table_args__ = (
        CheckConstraint(_in_check("budget_visibility", BudgetVisibility), name="budget_visibility"),
        CheckConstraint(_in_check("status", TripStatus), name="status"),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name="date_order"
        ),
    )

    title: Mapped[str] = mapped_column(String(150))
    destination: Mapped[str | None] = mapped_column(String(150))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    base_currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'EUR'"))
    budget_visibility: Mapped[str] = mapped_column(
        String(20), server_default=text(f"'{BudgetVisibility.PRIVATE}'")
    )
    status: Mapped[str] = mapped_column(String(20), server_default=text(f"'{TripStatus.PLANNING}'"))
    # Segreto di almeno 128 bit (base64url): chi lo conosce può vedere l'anteprima ed entrare
    invite_code: Mapped[str] = mapped_column(String(32), unique=True)
    invite_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now() + interval '14 days'")
    )
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id"))


class TripMember(Base):
    __tablename__ = "trip_members"
    __table_args__ = (
        CheckConstraint(_in_check("role", MemberRole), name="role"),
        CheckConstraint(
            _in_check("participation_status", ParticipationStatus), name="participation_status"
        ),
        CheckConstraint("personal_budget_limit >= 0", name="personal_budget_limit_non_negative"),
        CheckConstraint("penny_allocation_count >= 0", name="penny_allocation_count_non_negative"),
        # "I miei viaggi": ricerca per utente (la PK parte da trip_id)
        Index("ix_trip_members_user_id", "user_id"),
    )

    trip_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(20), server_default=text(f"'{MemberRole.EDITOR}'"))
    participation_status: Mapped[str] = mapped_column(
        String(30), server_default=text(f"'{ParticipationStatus.CONFIRMED}'")
    )
    # Privato per definizione: mai restituito agli altri con budget_visibility = PRIVATE,
    # mai scritto in audit_logs
    personal_budget_limit: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    penny_allocation_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

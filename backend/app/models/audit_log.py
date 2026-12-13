from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AuditEntity(StrEnum):
    EXPENSE = "EXPENSE"
    SETTLEMENT = "SETTLEMENT"
    ITEM = "ITEM"
    MEMBER = "MEMBER"
    TRIP = "TRIP"


class AuditAction(StrEnum):
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"


class AuditLog(Base):
    """Storico immutabile del viaggio: si scrive nella stessa transazione dell'operazione."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ({})".format(", ".join(repr(e.value) for e in AuditEntity)),
            name="entity_type",
        ),
        CheckConstraint(
            "action IN ({})".format(", ".join(repr(a.value) for a in AuditAction)),
            name="action",
        ),
        # Storico dal più recente con paginazione a cursore su id (?before=<id>)
        Index("ix_audit_logs_trip_id_id", "trip_id", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    trip_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE")
    )
    actor_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id"))
    entity_type: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    action: Mapped[str] = mapped_column(String(20))
    old_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    new_values: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

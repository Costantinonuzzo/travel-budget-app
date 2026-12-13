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
    SmallInteger,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin
from app.models.item import ItemCategory


class SplitMode(StrEnum):
    EQUAL = "EQUAL"  # in parti uguali tra tutti i viaggiatori confermati
    SELECTIVE = "SELECTIVE"  # in parti uguali tra le persone scelte
    PERCENTAGE = "PERCENTAGE"  # percentuali che sommano a 100
    EXACT = "EXACT"  # importi esatti che sommano al totale


def _in_check(column: str, values: type[StrEnum]) -> str:
    return f"{column} IN ({', '.join(repr(v.value) for v in values)})"


class Expense(UUIDPrimaryKeyMixin, CreatedAtMixin, Base):
    """Spesa reale. Si elimina solo in modo logico (deleted_at) per lo storico."""

    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint(_in_check("category", ItemCategory), name="category"),
        CheckConstraint(_in_check("split_mode", SplitMode), name="split_mode"),
        CheckConstraint("amount_original > 0", name="amount_original_positive"),
        CheckConstraint("amount_base > 0", name="amount_base_positive"),
        CheckConstraint("exchange_rate_frozen > 0", name="exchange_rate_positive"),
        # Spese attive del viaggio (elenco, bilancio, budget)
        Index("ix_expenses_trip_active", "trip_id", postgresql_where=text("deleted_at IS NULL")),
        Index(
            "ix_expenses_linked_item",
            "linked_item_id",
            postgresql_where=text("linked_item_id IS NOT NULL AND deleted_at IS NULL"),
        ),
    )

    trip_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE")
    )
    linked_item_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("trip_items.id", ondelete="SET NULL")
    )
    # Con una tappa collegata: true = acconto (il resto stimato resta pianificato),
    # false = pagamento completo (la tappa esce dal pianificato)
    is_deposit: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    description: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(30))
    expense_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    amount_original: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency_original: Mapped[str] = mapped_column(CHAR(3))
    exchange_rate_frozen: Mapped[Decimal] = mapped_column(Numeric(14, 6))
    amount_base: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    is_bank_override: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    split_mode: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ExpensePayer(Base):
    __tablename__ = "expense_payers"
    __table_args__ = (CheckConstraint("amount_paid_base > 0", name="amount_paid_positive"),)

    expense_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("expenses.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True
    )
    amount_paid_base: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class ExpenseSplit(Base):
    __tablename__ = "expense_splits"
    __table_args__ = (CheckConstraint("amount_owed_base >= 0", name="amount_owed_non_negative"),)

    expense_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("expenses.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True
    )
    amount_owed_base: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    # Percentuale per PERCENTAGE, null negli altri casi
    share_value: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))


class IdempotencyKey(Base):
    """Risposta già data a una scrittura contabile, per non duplicarla su retry o doppio clic."""

    __tablename__ = "idempotency_keys"
    __table_args__ = (Index("ix_idempotency_keys_expires_at", "expires_at"),)

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    idempotency_key: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    endpoint: Mapped[str] = mapped_column(String(100))
    request_hash: Mapped[str] = mapped_column(CHAR(64))
    response_status: Mapped[int] = mapped_column(SmallInteger)
    response_body: Mapped[dict[str, object]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now() + interval '7 days'")
    )

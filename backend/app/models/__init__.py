"""Registro dei modelli: importare qui ogni nuovo modulo perché Alembic lo veda."""

from app.models.audit_log import AuditAction, AuditEntity, AuditLog
from app.models.base import Base
from app.models.expense import Expense, ExpensePayer, ExpenseSplit, IdempotencyKey, SplitMode
from app.models.item import (
    ItemCategory,
    ItemParticipant,
    ItemStatus,
    ItemVote,
    PricingMode,
    TripItem,
    VoteValue,
)
from app.models.refresh_token import RefreshToken
from app.models.trip import (
    BudgetVisibility,
    MemberRole,
    ParticipationStatus,
    Trip,
    TripMember,
    TripStatus,
)
from app.models.user import User

__all__ = [
    "AuditAction",
    "AuditEntity",
    "AuditLog",
    "Base",
    "BudgetVisibility",
    "Expense",
    "ExpensePayer",
    "ExpenseSplit",
    "IdempotencyKey",
    "ItemCategory",
    "ItemParticipant",
    "ItemStatus",
    "ItemVote",
    "MemberRole",
    "ParticipationStatus",
    "PricingMode",
    "RefreshToken",
    "SplitMode",
    "Trip",
    "TripItem",
    "TripMember",
    "TripStatus",
    "User",
    "VoteValue",
]

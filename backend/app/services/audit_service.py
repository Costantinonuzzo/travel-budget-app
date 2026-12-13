"""Scrittura dello storico immutabile (audit_logs).

Le voci si aggiungono alla sessione del chiamante, che le conferma insieme
all'operazione: o entrambe o nessuna.
"""

from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditAction, AuditEntity, AuditLog

# Campi che non devono mai finire nello storico (regole di business §5.4)
PRIVATE_FIELDS = frozenset({"personal_budget_limit"})


def _to_json(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if isinstance(value, UUID):
        return str(value)
    # Paganti e quote delle spese: dizionari annidati con chiavi UUID e importi Decimal
    if isinstance(value, Mapping):
        return {str(_to_json(key)): _to_json(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_to_json(item) for item in value]
    return value


def _clean(values: Mapping[str, Any] | None) -> dict[str, Any] | None:
    if values is None:
        return None
    return {key: _to_json(value) for key, value in values.items() if key not in PRIVATE_FIELDS}


def record(
    db: AsyncSession,
    *,
    trip_id: UUID,
    actor_id: UUID,
    entity_type: AuditEntity,
    entity_id: UUID,
    action: AuditAction,
    old: Mapping[str, Any] | None = None,
    new: Mapping[str, Any] | None = None,
) -> None:
    db.add(
        AuditLog(
            trip_id=trip_id,
            actor_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            old_values=_clean(old),
            new_values=_clean(new),
        )
    )

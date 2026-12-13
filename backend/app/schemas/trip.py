from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)

from app.models import AuditAction, AuditEntity, BudgetVisibility, MemberRole, ParticipationStatus
from app.schemas.common import Money, SignedMoney
from app.schemas.user import CurrencyCode

TripTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
Destination = Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)]
# Stati che un partecipante può scegliere da sé; WITHDRAWN_OPEN_BALANCE e LEFT li decide il sistema
SelectableStatus = Literal[ParticipationStatus.CONFIRMED, ParticipationStatus.MAYBE]

DATE_ORDER_MESSAGE = "La data di fine non può precedere quella di inizio."


def _blank_to_none(value: str | None) -> str | None:
    return value or None


# ------------------------------------------------------------------ richieste


class TripCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: TripTitle
    destination: Destination | None = None
    start_date: date | None = None
    end_date: date | None = None
    base_currency: CurrencyCode | None = Field(
        default=None, description="Codice ISO 4217; se assente si usa la valuta preferita"
    )
    budget_visibility: BudgetVisibility = BudgetVisibility.PRIVATE
    personal_budget_limit: Money | None = Field(
        default=None, description="Budget massimo dell'organizzatore, privato"
    )

    _destination = field_validator("destination")(_blank_to_none)

    @field_validator("end_date")
    @classmethod
    def _end_after_start(cls, value: date | None, info: ValidationInfo) -> date | None:
        start = info.data.get("start_date")
        if value is not None and start is not None and value < start:
            raise ValueError(DATE_ORDER_MESSAGE)
        return value


class TripUpdate(BaseModel):
    """Aggiornamento parziale: i campi assenti restano invariati, null svuota i facoltativi."""

    model_config = ConfigDict(extra="forbid")

    title: TripTitle | None = None
    destination: Destination | None = None
    start_date: date | None = None
    end_date: date | None = None
    budget_visibility: BudgetVisibility | None = None

    _destination = field_validator("destination")(_blank_to_none)

    @field_validator("title", "budget_visibility")
    @classmethod
    def _not_null(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("Il campo non può essere vuoto.")
        return value


class InviteRegenerate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expires_in_days: int = Field(default=14, ge=1, le=30)


class JoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    participation_status: SelectableStatus = ParticipationStatus.CONFIRMED
    personal_budget_limit: Money | None = None


class MemberSelfUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    participation_status: SelectableStatus | None = None
    personal_budget_limit: Money | None = None

    @field_validator("participation_status")
    @classmethod
    def _status_not_null(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Lo stato di partecipazione non può essere vuoto.")
        return value


class MemberRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: MemberRole


# ------------------------------------------------------------------- risposte


class InviteInfo(BaseModel):
    invite_code: str
    invite_expires_at: datetime


class TripSummary(BaseModel):
    id: UUID
    title: str
    destination: str | None
    start_date: date | None
    end_date: date | None
    base_currency: str
    budget_visibility: BudgetVisibility
    status: str
    member_count: int
    my_role: MemberRole
    my_participation_status: ParticipationStatus


class TripDetail(TripSummary):
    created_by: UUID
    created_at: datetime
    my_personal_budget_limit: Money | None
    invite: InviteInfo | None = Field(description="Presente solo per gli ADMIN del viaggio")


class InvitePreview(BaseModel):
    title: str
    destination: str | None
    start_date: date | None
    end_date: date | None
    base_currency: str
    organizer_name: str
    member_count: int
    member_trip_id: UUID | None = Field(
        description="Valorizzato se chi chiama è già membro: il client può aprire il viaggio"
    )


class MemberOut(BaseModel):
    user_id: UUID
    display_name: str
    role: MemberRole
    participation_status: ParticipationStatus
    joined_at: datetime
    personal_budget_limit: Money | None = Field(
        description="null per gli altri membri se il viaggio ha budget privati"
    )


class LeaveResult(BaseModel):
    participation_status: ParticipationStatus
    open_balance: SignedMoney = Field(
        description="Pagato meno dovuto: positivo se il gruppo ti deve, negativo se devi tu"
    )


class AuditLogOut(BaseModel):
    id: int
    entity_type: AuditEntity
    entity_id: UUID
    action: AuditAction
    actor_id: UUID
    actor_name: str
    old_values: dict[str, Any] | None
    new_values: dict[str, Any] | None
    created_at: datetime


class AuditLogPage(BaseModel):
    items: list[AuditLogOut]
    next_before: int | None = Field(description="Da passare come ?before= per la pagina dopo")

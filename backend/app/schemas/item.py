from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from pydantic import (
    AfterValidator,
    AnyHttpUrl,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)

from app.models import ItemCategory, ItemStatus, PricingMode, VoteValue
from app.schemas.common import Money
from app.schemas.user import CurrencyCode

ItemTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
LocationName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
DATETIME_ORDER_MESSAGE = "La fine non può precedere l'inizio."


def _url_to_str(value: AnyHttpUrl) -> str:
    return str(value)


# Solo http/https: un link "javascript:" nella scheda sarebbe un XSS cliccabile
WebUrl = Annotated[AnyHttpUrl, Field(max_length=2000), AfterValidator(_url_to_str)]
Latitude = Annotated[Decimal, Field(ge=-90, le=90, max_digits=9, decimal_places=6)]
Longitude = Annotated[Decimal, Field(ge=-180, le=180, max_digits=9, decimal_places=6)]


def _blank_to_none(value: str | None) -> str | None:
    return value or None


class _ItemFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location_name: LocationName | None = None
    _location = field_validator("location_name")(_blank_to_none)

    @field_validator("end_datetime", check_fields=False)
    @classmethod
    def _end_after_start(cls, value: datetime | None, info: ValidationInfo) -> datetime | None:
        start = info.data.get("start_datetime")
        if value is not None and start is not None and value < start:
            raise ValueError(DATETIME_ORDER_MESSAGE)
        return value


class ItemCreate(_ItemFields):
    title: ItemTitle
    category: ItemCategory
    pricing_mode: PricingMode = Field(
        description="Obbligatorio: totale da dividere tra chi partecipa o prezzo fisso a testa"
    )
    estimated_cost_original: Money = Decimal("0")
    original_currency: CurrencyCode | None = Field(
        default=None, description="In v0.1 deve coincidere con la valuta del viaggio"
    )
    external_url: WebUrl | None = None
    image_url: WebUrl | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    is_multi_day: bool = False
    start_datetime: AwareDatetime | None = None
    end_datetime: AwareDatetime | None = None


class ItemUpdate(_ItemFields):
    """Aggiornamento parziale: i campi assenti restano invariati, null svuota i facoltativi."""

    title: ItemTitle | None = None
    category: ItemCategory | None = None
    pricing_mode: PricingMode | None = None
    estimated_cost_original: Money | None = None
    external_url: WebUrl | None = None
    image_url: WebUrl | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    is_multi_day: bool | None = None
    start_datetime: AwareDatetime | None = None
    end_datetime: AwareDatetime | None = None

    @field_validator("title", "category", "pricing_mode", "estimated_cost_original", "is_multi_day")
    @classmethod
    def _not_null(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("Il campo non può essere vuoto.")
        return value


class VoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vote: VoteValue


class ParticipationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_participating: bool


class PaymentStatus(StrEnum):
    UNPAID = "UNPAID"
    DEPOSIT = "DEPOSIT"  # finora solo acconti: il resto stimato è ancora da pagare
    PAID = "PAID"  # c'è un pagamento completo collegato


class VoteSummary(BaseModel):
    approve: int
    neutral: int
    oppose: int


class ItemOut(BaseModel):
    id: UUID
    title: str
    category: ItemCategory
    status: ItemStatus
    pricing_mode: PricingMode
    external_url: str | None
    image_url: str | None
    location_name: str | None
    latitude: Decimal | None
    longitude: Decimal | None
    is_multi_day: bool
    start_datetime: datetime | None
    end_datetime: datetime | None
    created_by: UUID
    created_by_name: str
    created_at: datetime
    updated_at: datetime
    # Dati economici e voti: null per i VIEWER (specifica API §2.4)
    estimated_cost_original: Money | None
    original_currency: str | None
    estimated_cost_base: Money | None = Field(description="In v0.1 uguale al costo originale")
    share_per_person: Money | None = Field(
        description="Quota stimata a testa tra chi partecipa (arrotondata al centesimo)"
    )
    participants_count: int | None
    my_participation: bool | None
    votes: VoteSummary | None
    my_vote: VoteValue | None
    paid_amount_base: Money | None = Field(
        description="Somma delle spese collegate alla scheda (acconti e saldo)"
    )
    payment_status: PaymentStatus | None

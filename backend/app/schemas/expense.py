from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Self
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models import ItemCategory, SplitMode
from app.schemas.common import Money
from app.schemas.user import CurrencyCode

ExpenseDescription = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
PositiveMoney = Annotated[
    Decimal,
    Field(gt=0, max_digits=12, decimal_places=2, examples=["120.00"]),
    PlainSerializer(lambda value: f"{value:.2f}", return_type=str, when_used="json"),
]
Percentage = Annotated[
    Decimal,
    Field(gt=0, le=100, max_digits=5, decimal_places=2, examples=["40.00"]),
    PlainSerializer(lambda value: f"{value:.2f}", return_type=str, when_used="json"),
]
Rate = Annotated[
    Decimal, PlainSerializer(lambda value: f"{value:.6f}", return_type=str, when_used="json")
]
PercentOut = Annotated[
    Decimal, PlainSerializer(lambda value: f"{value:.2f}", return_type=str, when_used="json")
]
MAX_PEOPLE = 50


def _no_duplicates(user_ids: Sequence[UUID], label: str) -> None:
    if len(set(user_ids)) != len(user_ids):
        raise ValueError(f"La stessa persona compare due volte tra {label}.")


class PayerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID
    amount_paid_base: PositiveMoney


class SplitIn(BaseModel):
    """Una riga della divisione: percentuale (PERCENTAGE) o importo esatto (EXACT)."""

    model_config = ConfigDict(extra="forbid")

    user_id: UUID
    share_value: Percentage | None = None
    amount_owed_base: PositiveMoney | None = None


class _SplitPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payers: list[PayerIn] | None = Field(
        default=None,
        max_length=MAX_PEOPLE,
        description="Chi ha pagato e quanto. Se assente ha pagato tutto chi registra la spesa",
    )
    participants: list[UUID] | None = Field(
        default=None,
        max_length=MAX_PEOPLE,
        description="Solo per SELECTIVE: le persone tra cui dividere in parti uguali",
    )
    splits: list[SplitIn] | None = Field(
        default=None,
        max_length=MAX_PEOPLE,
        description="Solo per PERCENTAGE (share_value) ed EXACT (amount_owed_base)",
    )

    @field_validator("payers")
    @classmethod
    def _payers_unique(cls, value: list[PayerIn] | None) -> list[PayerIn] | None:
        if value is not None:
            if not value:
                raise ValueError("Indica almeno una persona che ha pagato.")
            _no_duplicates([payer.user_id for payer in value], "i paganti")
        return value

    @field_validator("participants")
    @classmethod
    def _participants_unique(cls, value: list[UUID] | None) -> list[UUID] | None:
        if value is not None:
            _no_duplicates(value, "i partecipanti")
        return value

    @field_validator("splits")
    @classmethod
    def _splits_unique(cls, value: list[SplitIn] | None) -> list[SplitIn] | None:
        if value is not None:
            _no_duplicates([split.user_id for split in value], "le quote")
        return value


def check_split_inputs(
    mode: SplitMode, participants: list[UUID] | None, splits: list[SplitIn] | None
) -> None:
    """Ogni modalità vuole i suoi dati e solo quelli (specifica API §2.5)."""
    if mode == SplitMode.EQUAL:
        if participants is not None or splits is not None:
            raise ValueError(
                "Con la divisione in parti uguali tra tutti non servono partecipanti o quote: "
                "per scegliere le persone usa SELECTIVE."
            )
    elif mode == SplitMode.SELECTIVE:
        if not participants:
            raise ValueError("Scegli almeno una persona tra cui dividere la spesa.")
        if splits is not None:
            raise ValueError("Con SELECTIVE si inviano solo i partecipanti, non le quote.")
    else:
        if not splits:
            raise ValueError("Indica le quote di almeno una persona.")
        if participants is not None:
            raise ValueError("Con percentuali o importi esatti si inviano solo le quote.")
        wanted = "share_value" if mode == SplitMode.PERCENTAGE else "amount_owed_base"
        other = "amount_owed_base" if mode == SplitMode.PERCENTAGE else "share_value"
        for split in splits:
            if getattr(split, wanted) is None or getattr(split, other) is not None:
                raise ValueError(f"Con {mode.value} ogni quota indica solo {wanted}.")


class ExpenseCreate(_SplitPayload):
    description: ExpenseDescription
    category: ItemCategory
    expense_date: AwareDatetime
    amount_original: PositiveMoney
    currency_original: CurrencyCode | None = Field(
        default=None, description="In v0.1 deve coincidere con la valuta del viaggio"
    )
    split_mode: SplitMode
    linked_item_id: UUID | None = Field(
        default=None, description="Tappa o proposta pagata con questa spesa"
    )
    is_deposit: bool = Field(
        default=False,
        description="Con una tappa collegata: true se è un acconto e il resto va ancora pagato",
    )

    @model_validator(mode="after")
    def _split_inputs(self) -> Self:
        check_split_inputs(self.split_mode, self.participants, self.splits)
        return self


class ExpenseUpdate(_SplitPayload):
    """Aggiornamento parziale. Payers e quote si ricalcolano sempre per intero."""

    description: ExpenseDescription | None = None
    category: ItemCategory | None = None
    expense_date: AwareDatetime | None = None
    amount_original: PositiveMoney | None = None
    currency_original: CurrencyCode | None = None
    split_mode: SplitMode | None = None
    linked_item_id: UUID | None = None
    is_deposit: bool | None = None

    @field_validator(
        "description",
        "category",
        "expense_date",
        "amount_original",
        "currency_original",
        "split_mode",
        "is_deposit",
        "payers",
    )
    @classmethod
    def _not_null(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("Il campo non può essere vuoto.")
        return value


class ExpensePayerOut(BaseModel):
    user_id: UUID
    display_name: str
    amount_paid_base: Money


class ExpenseSplitOut(BaseModel):
    user_id: UUID
    display_name: str
    amount_owed_base: Money
    share_value: PercentOut | None = Field(
        description="Percentuale con PERCENTAGE, altrimenti null", examples=["40.00"]
    )


class ExpenseOut(BaseModel):
    id: UUID
    description: str
    category: ItemCategory
    expense_date: datetime
    amount_original: Money
    currency_original: str
    exchange_rate_frozen: Rate = Field(examples=["1.000000"])
    amount_base: Money
    is_bank_override: bool
    split_mode: SplitMode
    linked_item_id: UUID | None
    linked_item_title: str | None
    is_deposit: bool
    payers: list[ExpensePayerOut]
    splits: list[ExpenseSplitOut]
    my_share: Money = Field(description="Quanto tocca a me di questa spesa (0.00 se non ci sono)")
    created_by: UUID
    created_by_name: str
    created_at: datetime
    updated_at: datetime

from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models import ItemCategory
from app.schemas.common import Money, SignedMoney


class BudgetScope(StrEnum):
    CONFIRMED = "CONFIRMED"  # quote divise solo tra i confermati (default)
    ALL = "ALL"  # include anche gli "in forse" nel divisore


class SemaphoreStatus(StrEnum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"
    NO_DATA = "NO_DATA"  # nessun partecipante del perimetro ha indicato un budget


class CategoryAmounts(BaseModel):
    spent: Money
    planned: Money


class PersonalBudget(BaseModel):
    budget_limit: Money | None
    spent: Money = Field(description="S: proprie quote sulle spese reali")
    planned: Money = Field(description="P: proprie quote sulle tappe confermate non ancora pagate")
    remaining: SignedMoney | None = Field(description="R = budget - (S + P); null senza budget")
    utilization_pct: float | None = Field(description="(S + P) / budget in percentuale")
    by_category: dict[ItemCategory, CategoryAmounts]


class GroupSemaphore(BaseModel):
    status: SemaphoreStatus
    message: str
    members_in_scope: int = Field(description="Viaggiatori nel perimetro scelto")
    members_with_budget: int = Field(description="Quanti di loro hanno indicato un budget")
    common_threshold_visible: bool
    common_threshold: Money | None = Field(
        description="Budget minimo tra i confermati: solo se i budget sono pubblici"
    )


class BudgetSummary(BaseModel):
    base_currency: str
    scope: BudgetScope
    active_participants_count: int = Field(description="Viaggiatori che dividono le quote")
    confirmed_count: int
    maybe_count: int
    personal: PersonalBudget
    group_semaphore: GroupSemaphore


class SimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: UUID


class BudgetSimulation(BaseModel):
    item_id: UUID
    my_share: Money | None = Field(description="La propria quota sulla scheda simulata")
    current: BudgetSummary
    simulated: BudgetSummary = Field(description="Come sarebbe con la scheda confermata")

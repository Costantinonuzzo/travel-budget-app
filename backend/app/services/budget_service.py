"""Budget personale tripartito (Speso, Pianificato, Residuo) e semaforo di gruppo.

Regole (docs/01-product/regole_di_business, §1-2):
- S somma le proprie quote sulle spese reali registrate.
- P somma le proprie quote sulle tappe dell'itinerario (confermate o da riprogrammare)
  a cui si partecipa; le proposte in lavagna non contano, servono solo alla simulazione.
- Quota: costo totale diviso tra chi partecipa, oppure prezzo fisso a persona.
- Anti doppio conteggio: una tappa con un pagamento completo collegato esce da P (la
  spesa reale è già in S); con soli acconti in P resta la differenza ancora da pagare.
- Semaforo: caso peggiore tra i viaggiatori del perimetro che hanno indicato un budget.
  Verde fino all'80% del budget, giallo fino al 100%, rosso oltre. I budget altrui
  non escono mai dal server.
"""

from collections import defaultdict
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.models import (
    BudgetVisibility,
    Expense,
    ExpenseSplit,
    ItemCategory,
    ItemParticipant,
    MemberRole,
    ParticipationStatus,
    PricingMode,
    TripItem,
    TripMember,
)
from app.schemas.budget import (
    BudgetScope,
    BudgetSimulation,
    BudgetSummary,
    CategoryAmounts,
    GroupSemaphore,
    PersonalBudget,
    SemaphoreStatus,
)
from app.services.item_service import CENT, ITINERARY_STATUSES, load_payments, share_of
from app.services.trip_service import TripAccess

ZERO = Decimal("0.00")
YELLOW_THRESHOLD = Decimal("0.80")
SEMAPHORE_MESSAGES = {
    SemaphoreStatus.GREEN: "In budget per tutti",
    SemaphoreStatus.YELLOW: "Vicino al limite per almeno un partecipante",
    SemaphoreStatus.RED: "Fuori budget per almeno un partecipante",
    SemaphoreStatus.NO_DATA: "Nessuno ha ancora indicato un budget",
}


@dataclass(frozen=True)
class _Traveller:
    user_id: UUID
    status: str
    budget_limit: Decimal | None


@dataclass(frozen=True)
class _Cost:
    item_id: UUID
    category: str
    pricing_mode: str
    amount: Decimal
    opted_out: frozenset[UUID]
    deposits: Decimal = ZERO  # acconti già registrati come spese reali
    fully_paid: bool = False  # c'è un pagamento completo collegato


Spent = dict[UUID, dict[str, Decimal]]


def _share_still_planned(cost: _Cost, participants: int) -> Decimal | None:
    """Quota a testa di quanto resta da pagare sulla tappa."""
    if cost.fully_paid or participants == 0:
        return None
    if cost.deposits == 0:
        return share_of(cost.amount, cost.pricing_mode, participants)
    total = cost.amount * (participants if cost.pricing_mode == PricingMode.FIXED_PER_PERSON else 1)
    remaining = max(ZERO, total - cost.deposits)
    return (remaining / participants).quantize(CENT, rounding=ROUND_HALF_UP)


def _scope_members(travellers: list[_Traveller], scope: BudgetScope) -> set[UUID]:
    allowed = {ParticipationStatus.CONFIRMED}
    if scope == BudgetScope.ALL:
        allowed.add(ParticipationStatus.MAYBE)
    return {t.user_id for t in travellers if t.status in allowed}


def _planned_for(user_id: UUID, costs: list[_Cost], scope_members: set[UUID]) -> dict[str, Decimal]:
    """Quote pianificate di un viaggiatore per categoria.

    Il divisore include sempre la persona stessa: per chi è "in forse" e guarda il
    perimetro dei soli confermati, mostra quanto spenderebbe venendo.
    """
    planned: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for cost in costs:
        if user_id in cost.opted_out:
            continue
        participants = len((scope_members | {user_id}) - cost.opted_out)
        share = _share_still_planned(cost, participants)
        if share is not None:
            planned[cost.category] += share
    return planned


def _utilization(used: Decimal, limit: Decimal) -> Decimal:
    if limit == 0:
        return Decimal(0) if used == 0 else Decimal("Infinity")
    return used / limit


def _semaphore_status(ratio: Decimal) -> SemaphoreStatus:
    if ratio > 1:
        return SemaphoreStatus.RED
    if ratio > YELLOW_THRESHOLD:
        return SemaphoreStatus.YELLOW
    return SemaphoreStatus.GREEN


async def _load_travellers(db: AsyncSession, trip_id: UUID) -> list[_Traveller]:
    rows = await db.execute(
        select(
            TripMember.user_id, TripMember.participation_status, TripMember.personal_budget_limit
        ).where(
            TripMember.trip_id == trip_id,
            TripMember.participation_status.in_(
                (ParticipationStatus.CONFIRMED, ParticipationStatus.MAYBE)
            ),
            TripMember.role != MemberRole.VIEWER,
        )
    )
    return [_Traveller(user_id, status_, limit) for user_id, status_, limit in rows]


async def _load_costs(db: AsyncSession, trip_id: UUID, extra: TripItem | None) -> list[_Cost]:
    items = list(
        await db.scalars(
            select(TripItem).where(
                TripItem.trip_id == trip_id, TripItem.status.in_(ITINERARY_STATUSES)
            )
        )
    )
    if extra is not None and all(item.id != extra.id for item in items):
        items.append(extra)
    if not items:
        return []
    item_ids = [item.id for item in items]
    opted_out: dict[UUID, set[UUID]] = defaultdict(set)
    for item_id, user_id in await db.execute(
        select(ItemParticipant.item_id, ItemParticipant.user_id).where(
            ItemParticipant.item_id.in_(item_ids),
            ItemParticipant.is_participating.is_(False),
        )
    ):
        opted_out[item_id].add(user_id)
    payments = await load_payments(db, item_ids)
    return [
        _Cost(
            item_id=item.id,
            category=item.category,
            pricing_mode=item.pricing_mode,
            amount=item.estimated_cost_original,
            opted_out=frozenset(opted_out[item.id]),
            deposits=payments[item.id].deposits,
            fully_paid=payments[item.id].fully_paid,
        )
        for item in items
    ]


async def _load_spent(db: AsyncSession, trip_id: UUID) -> Spent:
    spent: Spent = defaultdict(lambda: defaultdict(lambda: ZERO))
    for user_id, category, total in await db.execute(
        select(ExpenseSplit.user_id, Expense.category, func.sum(ExpenseSplit.amount_owed_base))
        .join(Expense, Expense.id == ExpenseSplit.expense_id)
        .where(Expense.trip_id == trip_id, Expense.deleted_at.is_(None))
        .group_by(ExpenseSplit.user_id, Expense.category)
    ):
        spent[user_id][category] += total
    return spent


def _total(amounts: dict[str, Decimal] | None) -> Decimal:
    return sum((amounts or {}).values(), ZERO)


def _summary(
    access: TripAccess,
    travellers: list[_Traveller],
    costs: list[_Cost],
    spent: Spent,
    scope: BudgetScope,
) -> BudgetSummary:
    members = _scope_members(travellers, scope)
    me = access.user.id

    my_planned = _planned_for(me, costs, members)
    my_spent = spent.get(me, {})
    planned_total = _total(my_planned)
    spent_total = _total(my_spent)
    limit = access.member.personal_budget_limit
    used = spent_total + planned_total
    personal = PersonalBudget(
        budget_limit=limit,
        spent=spent_total,
        planned=planned_total,
        remaining=None if limit is None else limit - used,
        utilization_pct=(
            None if limit is None or limit == 0 else round(float(used / limit * 100), 2)
        ),
        by_category={
            category: CategoryAmounts(
                spent=my_spent.get(category, ZERO), planned=my_planned[category]
            )
            for category in ItemCategory
        },
    )

    in_scope = [t for t in travellers if t.user_id in members]
    with_budget = [t for t in in_scope if t.budget_limit is not None]
    if with_budget:
        worst = max(
            _utilization(
                _total(spent.get(t.user_id)) + _total(_planned_for(t.user_id, costs, members)),
                t.budget_limit,
            )
            for t in with_budget
            if t.budget_limit is not None
        )
        semaphore_status = _semaphore_status(worst)
    else:
        semaphore_status = SemaphoreStatus.NO_DATA

    public = access.trip.budget_visibility == BudgetVisibility.PUBLIC
    confirmed_limits = [
        t.budget_limit
        for t in travellers
        if t.status == ParticipationStatus.CONFIRMED and t.budget_limit is not None
    ]
    return BudgetSummary(
        base_currency=access.trip.base_currency,
        scope=scope,
        active_participants_count=len(members),
        confirmed_count=sum(t.status == ParticipationStatus.CONFIRMED for t in travellers),
        maybe_count=sum(t.status == ParticipationStatus.MAYBE for t in travellers),
        personal=personal,
        group_semaphore=GroupSemaphore(
            status=semaphore_status,
            message=SEMAPHORE_MESSAGES[semaphore_status],
            members_in_scope=len(in_scope),
            members_with_budget=len(with_budget),
            common_threshold_visible=public,
            # Con i budget privati la soglia comune rivelerebbe il budget di qualcuno
            common_threshold=min(confirmed_limits) if public and confirmed_limits else None,
        ),
    )


async def get_summary(db: AsyncSession, access: TripAccess, scope: BudgetScope) -> BudgetSummary:
    travellers = await _load_travellers(db, access.trip.id)
    costs = await _load_costs(db, access.trip.id, None)
    spent = await _load_spent(db, access.trip.id)
    return _summary(access, travellers, costs, spent, scope)


async def simulate(
    db: AsyncSession, access: TripAccess, item_id: UUID, scope: BudgetScope
) -> BudgetSimulation:
    item = await db.scalar(
        select(TripItem).where(TripItem.id == item_id, TripItem.trip_id == access.trip.id)
    )
    if item is None:
        raise AppError("RESOURCE_NOT_FOUND", "Scheda non trovata.", status.HTTP_404_NOT_FOUND)
    travellers = await _load_travellers(db, access.trip.id)
    current_costs = await _load_costs(db, access.trip.id, None)
    simulated_costs = await _load_costs(db, access.trip.id, item)
    spent = await _load_spent(db, access.trip.id)
    members = _scope_members(travellers, scope)
    opted_out = set(
        await db.scalars(
            select(ItemParticipant.user_id).where(
                ItemParticipant.item_id == item.id, ItemParticipant.is_participating.is_(False)
            )
        )
    )
    my_share: Decimal | None = None
    if access.user.id not in opted_out:
        participants = len((members | {access.user.id}) - opted_out)
        item_cost = next(cost for cost in simulated_costs if cost.item_id == item.id)
        my_share = _share_still_planned(item_cost, participants)
    return BudgetSimulation(
        item_id=item.id,
        my_share=my_share,
        current=_summary(access, travellers, current_costs, spent, scope),
        simulated=_summary(access, travellers, simulated_costs, spent, scope),
    )

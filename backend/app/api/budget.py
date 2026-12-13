from fastapi import APIRouter

from app.api.deps import DbSession, TripParticipant
from app.schemas.budget import BudgetScope, BudgetSimulation, BudgetSummary, SimulateRequest
from app.services import budget_service

router = APIRouter(prefix="/trips/{trip_id}/budget", tags=["Budget e semaforo"])


@router.get("/summary", summary="Il mio budget (speso, pianificato, residuo) e il semaforo")
async def budget_summary(
    access: TripParticipant, db: DbSession, scope: BudgetScope = BudgetScope.CONFIRMED
) -> BudgetSummary:
    return await budget_service.get_summary(db, access, scope)


@router.post("/simulate", summary="Impatto di una proposta se venisse confermata")
async def simulate(
    data: SimulateRequest,
    access: TripParticipant,
    db: DbSession,
    scope: BudgetScope = BudgetScope.CONFIRMED,
) -> BudgetSimulation:
    return await budget_service.simulate(db, access, data.item_id, scope)

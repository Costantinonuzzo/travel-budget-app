from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query, status
from fastapi.responses import JSONResponse

from app.api.deps import DbSession, TripParticipant
from app.models import ItemCategory
from app.schemas.expense import ExpenseCreate, ExpenseOut, ExpenseUpdate
from app.services import expense_service

router = APIRouter(prefix="/trips/{trip_id}/expenses", tags=["Spese"])


@router.get("", summary="Spese del viaggio, dalla più recente")
async def list_expenses(
    access: TripParticipant,
    db: DbSession,
    category: ItemCategory | None = None,
    payer_id: Annotated[UUID | None, Query(description="Solo le spese pagate da")] = None,
    linked_item_id: Annotated[UUID | None, Query(description="Solo quelle di una tappa")] = None,
) -> list[ExpenseOut]:
    return await expense_service.list_expenses(
        db, access, category=category, payer_id=payer_id, linked_item_id=linked_item_id
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ExpenseOut,
    summary="Registra una spesa",
    responses={409: {"description": "Somme che non quadrano o chiave di idempotenza riusata"}},
)
async def create_expense(
    data: ExpenseCreate,
    access: TripParticipant,
    db: DbSession,
    idempotency_key: Annotated[
        UUID | None,
        Header(
            alias="Idempotency-Key",
            description="UUID generato a ogni apertura del form: evita spese doppie sui retry",
        ),
    ] = None,
) -> JSONResponse:
    result = await expense_service.create_expense(db, access, data, idempotency_key)
    headers = {"Idempotent-Replayed": "true"} if result.replayed else None
    return JSONResponse(status_code=result.status_code, content=result.body, headers=headers)


@router.get("/{expense_id}", summary="Dettaglio di una spesa con paganti e quote")
async def get_expense(expense_id: UUID, access: TripParticipant, db: DbSession) -> ExpenseOut:
    return await expense_service.get_expense(db, access, expense_id)


@router.patch("/{expense_id}", summary="Modifica una spesa (paganti e quote ricalcolati)")
async def update_expense(
    expense_id: UUID, data: ExpenseUpdate, access: TripParticipant, db: DbSession
) -> ExpenseOut:
    return await expense_service.update_expense(db, access, expense_id, data)


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Elimina una spesa")
async def delete_expense(expense_id: UUID, access: TripParticipant, db: DbSession) -> None:
    await expense_service.delete_expense(db, access, expense_id)

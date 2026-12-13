from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.budget import router as budget_router
from app.api.expenses import router as expenses_router
from app.api.invites import router as invites_router
from app.api.items import router as items_router
from app.api.trips import router as trips_router
from app.api.users import router as users_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(trips_router)
api_v1_router.include_router(invites_router)
api_v1_router.include_router(items_router)
api_v1_router.include_router(budget_router)
api_v1_router.include_router(expenses_router)

# Prossimi tagli verticali della v0.1:
# balances/settlements

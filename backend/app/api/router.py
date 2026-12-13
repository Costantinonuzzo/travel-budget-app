from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.users import router as users_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)

# Prossimi tagli verticali della v0.1:
# trips/inviti/membri -> budget -> items/voti -> expenses -> balances/settlements -> audit

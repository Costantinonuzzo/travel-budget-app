from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.user import UserOut, UserUpdate

router = APIRouter(prefix="/users", tags=["Utenti"])


@router.get("/me", summary="Profilo dell'utente corrente")
async def read_me(user: CurrentUser) -> UserOut:
    # La lista sintetica dei viaggi arriverà con il taglio "viaggi e inviti"
    return UserOut.model_validate(user)


@router.patch("/me", summary="Aggiorna nome visualizzato o valuta preferita")
async def update_me(data: UserUpdate, user: CurrentUser, db: DbSession) -> UserOut:
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    for field, value in changes.items():
        setattr(user, field, value)
    if changes:
        await db.commit()
    return UserOut.model_validate(user)

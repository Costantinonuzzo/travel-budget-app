from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from app.api.deps import CurrentUser, DbSession, TrustedOrigin
from app.core.config import settings
from app.core.rate_limit import (
    client_ip,
    login_per_account,
    login_per_ip,
    refresh_per_ip,
    register_per_ip,
)
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserOut
from app.services import auth_service
from app.services.auth_service import AuthSession

router = APIRouter(prefix="/auth", tags=["Autenticazione"])

REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_PATH = "/api/v1/auth"

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)]


def _set_refresh_cookie(response: Response, session: AuthSession) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=session.refresh.token,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


def _token_response(response: Response, session: AuthSession) -> TokenResponse:
    _set_refresh_cookie(response, session)
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(
        access_token=session.access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserOut.model_validate(session.user),
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, summary="Registrazione")
async def register(
    data: RegisterRequest, request: Request, response: Response, db: DbSession
) -> TokenResponse:
    register_per_ip.hit(client_ip(request))
    session = await auth_service.register(db, data, request.headers.get("user-agent"))
    return _token_response(response, session)


@router.post("/login", summary="Accesso con email e password")
async def login(
    data: LoginRequest, request: Request, response: Response, db: DbSession
) -> TokenResponse:
    ip = client_ip(request)
    login_per_ip.hit(ip)
    login_per_account.hit(f"{ip}|{data.email}")
    session = await auth_service.login(db, data, request.headers.get("user-agent"))
    return _token_response(response, session)


@router.post(
    "/refresh",
    summary="Rinnovo dell'access token (ruota il refresh token)",
    dependencies=[TrustedOrigin],
)
async def refresh(
    request: Request,
    response: Response,
    db: DbSession,
    refresh_token: RefreshCookie = None,
) -> TokenResponse:
    refresh_per_ip.hit(client_ip(request))
    session = await auth_service.rotate_refresh_token(
        db, refresh_token, request.headers.get("user-agent")
    )
    return _token_response(response, session)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Esci da questo dispositivo",
    dependencies=[TrustedOrigin],
)
async def logout(response: Response, db: DbSession, refresh_token: RefreshCookie = None) -> None:
    await auth_service.logout(db, refresh_token)
    _clear_refresh_cookie(response)


@router.post(
    "/logout-all",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Esci da tutti i dispositivi",
    dependencies=[TrustedOrigin],
)
async def logout_all(response: Response, db: DbSession, user: CurrentUser) -> None:
    await auth_service.logout_all(db, user)
    _clear_refresh_cookie(response)

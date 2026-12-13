import asyncio
import logging

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db

router = APIRouter(prefix="/health", tags=["Health"])
logger = logging.getLogger(__name__)

DB_CHECK_TIMEOUT_SECONDS = 2.0


@router.get("/live", summary="Liveness probe del processo FastAPI")
async def health_live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", summary="Readiness probe con verifica connessione PostgreSQL")
async def health_ready(db: AsyncSession = Depends(get_db)) -> JSONResponse:
    try:
        await asyncio.wait_for(db.execute(text("SELECT 1")), timeout=DB_CHECK_TIMEOUT_SECONDS)
    except Exception:
        logger.warning("Readiness check fallito: database non raggiungibile", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "degraded", "database": "unreachable"},
        )
    return JSONResponse(content={"status": "ok", "database": "connected"})

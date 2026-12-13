from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.router import api_v1_router
from app.core.config import Settings, settings
from app.core.database import engine
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestContextMiddleware, configure_logging
from app.core.middleware import SecurityHeadersMiddleware

API_VERSION = "0.1.0"


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    yield
    await engine.dispose()


def create_app(config: Settings = settings) -> FastAPI:
    configure_logging(config.log_level)

    app = FastAPI(
        title=config.app_name,
        version=API_VERSION,
        lifespan=lifespan,
        debug=config.debug,
        # In produzione la documentazione interattiva non è esposta
        docs_url=None if config.is_production else "/docs",
        redoc_url=None,
        openapi_url=None if config.is_production else "/openapi.json",
    )

    # L'ultimo middleware aggiunto è il più esterno: il request_id avvolge tutto.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
    app.add_middleware(
        SecurityHeadersMiddleware,
        enable_hsts=config.is_production,
        strict_csp=config.is_production,
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(api_v1_router)

    return app


app = create_app()

"""Fixture di test.

I test usano un database PostgreSQL dedicato (TEST_DATABASE_URL, il cui nome deve
finire con "_test"). A inizio sessione lo schema viene azzerato e migrato con
Alembic; ogni test gira dentro una transazione annullata alla fine, quindi i test
non si sporcano a vicenda.
"""

import asyncio
import os
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from sqlalchemy.engine import make_url

DEFAULT_TEST_DATABASE_URL = (
    "postgresql+asyncpg://travel_app:travel_dev_password@127.0.0.1:5432/travel_budget_test"
)
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)

if not (make_url(TEST_DATABASE_URL).database or "").endswith("_test"):
    raise RuntimeError(
        "TEST_DATABASE_URL deve puntare a un database il cui nome finisce con '_test': "
        "i test ne cancellano il contenuto."
    )

# Da impostare PRIMA di importare l'app: settings ed engine si leggono all'import.
os.environ["APP_ENV"] = "test"
os.environ["DEBUG"] = "false"  # con DEBUG=true Starlette sostituisce gli handler di errore
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

from alembic import command  # noqa: E402
from app.core.database import get_db  # noqa: E402
from app.core.rate_limit import reset_all_limiters  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _run_in_fresh_loop(factory: Callable[[], Coroutine[Any, Any, None]]) -> None:
    """Esegue codice async in un thread separato, fuori dal loop di pytest-asyncio."""
    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(lambda: asyncio.run(factory())).result()


async def _reset_schema() -> None:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
    await engine.dispose()


def _alembic_upgrade_head() -> None:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["database_url"] = TEST_DATABASE_URL
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def migrated_database() -> Iterator[str]:
    _run_in_fresh_loop(_reset_schema)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pool.submit(_alembic_upgrade_head).result()
    yield TEST_DATABASE_URL


@pytest.fixture(scope="session")
async def db_engine(migrated_database: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(migrated_database, poolclass=NullPool)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    """Sessione legata a una transazione esterna che viene sempre annullata.

    Anche i commit fatti dai service diventano savepoint, quindi nulla resta nel DB.
    """
    async with db_engine.connect() as connection:
        outer = await connection.begin()
        session = AsyncSession(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
            autoflush=False,
        )
        try:
            yield session
        finally:
            await session.close()
            await outer.rollback()


@pytest.fixture(autouse=True)
def _reset_rate_limiters() -> Iterator[None]:
    reset_all_limiters()
    yield
    reset_all_limiters()


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncIterator[AsyncClient]:
    async def _override_get_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
    finally:
        app.dependency_overrides.clear()

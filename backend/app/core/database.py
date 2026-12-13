from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession]:
    """Dependency FastAPI: una sessione DB asincrona per richiesta.

    I service gestiscono esplicitamente commit/rollback (Unit of Work);
    qui ci limitiamo a chiudere la sessione e ad annullare ciò che non è stato confermato.
    """
    async with AsyncSessionLocal() as session:
        yield session

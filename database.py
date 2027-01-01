import logging
import os
from collections.abc import AsyncIterator

from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy import event

load_dotenv()
logger = logging.getLogger(__name__)
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:change-me@localhost:5432/lamsat_zain",
)
SQLITE_FALLBACK_URL = "sqlite+aiosqlite:///./lamsat_zain.db"

engine = None
SessionLocal = None
using_fallback = False


def _configure(url: str) -> None:
    global engine, SessionLocal
    engine = create_async_engine(url, pool_pre_ping=True)
    if url.startswith("sqlite+"):
        @event.listens_for(engine.sync_engine, "connect")
        def _enable_sqlite_foreign_keys(connection, _record) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def initialize_database() -> None:
    global using_fallback
    _configure(DATABASE_URL)
    try:
        async with engine.connect() as connection:
            await connection.exec_driver_sql("SELECT 1")
    except Exception as exc:
        if not DATABASE_URL.startswith(("postgresql://", "postgresql+")):
            raise
        logger.warning(
            "PostgreSQL is unavailable (%s); using local SQLite fallback at %s",
            type(exc).__name__,
            SQLITE_FALLBACK_URL,
        )
        await engine.dispose()
        _configure(SQLITE_FALLBACK_URL)
        async with engine.connect() as connection:
            await connection.exec_driver_sql("SELECT 1")
        using_fallback = True


async def get_session() -> AsyncIterator[AsyncSession]:
    if SessionLocal is None:
        raise RuntimeError("Database has not been initialized")
    async with SessionLocal() as session:
        yield session


async def close_database() -> None:
    if engine is not None:
        await engine.dispose()

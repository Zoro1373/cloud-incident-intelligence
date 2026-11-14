"""Database session factory and engine management.

Supports both PostgreSQL 16 (production/dev) and SQLite with aiosqlite (fast unit testing).
"""

from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from backend.app.core.config import settings
from backend.app.db.base import Base


def create_engine_for_url(url: str) -> AsyncEngine:
    """Create an asynchronous SQLAlchemy engine configured for the target dialect."""
    if "sqlite" in url:
        return create_async_engine(
            url,
            connect_args={"check_same_thread": False},
            echo=False,
        )
    return create_async_engine(
        url,
        pool_pre_ping=True,
        echo=False,
    )


# Default application async engine & sessionmaker
engine: AsyncEngine = create_engine_for_url(settings.DATABASE_URL)
async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session with automatic transaction management."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """Create all tables in the target database (used for testing and local bootstrapping)."""
    eng = target_engine or engine
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def drop_db(target_engine: AsyncEngine | None = None) -> None:
    """Drop all tables in the target database (used for test teardown)."""
    eng = target_engine or engine
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


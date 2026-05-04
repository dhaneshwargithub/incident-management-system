"""
database.py — Async PostgreSQL engine, session factory, and base model.
Uses SQLAlchemy async engine with asyncpg driver.
"""

import logging
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Engine & Session factory
# ---------------------------------------------------------------------------

engine: AsyncEngine = create_async_engine(
    settings.postgres_url,
    echo=False,          # Set True for SQL query logging in dev
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,  # Validate connections before use
)

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


# ---------------------------------------------------------------------------
# Declarative Base — imported by all model files
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass


# ---------------------------------------------------------------------------
# FastAPI dependency — yields a session per request
# ---------------------------------------------------------------------------

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Provide a transactional async DB session for FastAPI dependency injection.
    Automatically closes the session after the request completes.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ---------------------------------------------------------------------------
# Startup initialiser — creates all tables
# ---------------------------------------------------------------------------

async def init_db() -> None:
    """
    Create all database tables on application startup.
    Imports models here (not at module level) to avoid circular imports.
    """
    # Local import to avoid circular dependency: database → models → database
    from app.models import work_item, rca  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("PostgreSQL tables created / verified.")

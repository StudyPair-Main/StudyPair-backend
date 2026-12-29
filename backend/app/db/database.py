"""Async SQLAlchemy engine and request scoped sessions."""

from collections.abc import AsyncIterator
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings


def _async_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


@lru_cache(maxsize=1)
def _session_factory() -> async_sessionmaker[AsyncSession] | None:
    url = get_settings().database_url
    if not url:
        return None
    engine = create_async_engine(_async_database_url(url), pool_pre_ping=True)
    return async_sessionmaker(engine, expire_on_commit=False)


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    factory = _session_factory()
    if factory is None:
        raise HTTPException(status_code=503, detail="Database is not configured")
    return factory


async def get_db() -> AsyncIterator[AsyncSession]:
    factory = get_session_factory()
    async with factory() as session:
        yield session

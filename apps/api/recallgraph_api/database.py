from collections.abc import AsyncIterator

from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from recallgraph_api.settings import Settings, get_settings

metadata = MetaData()


def create_engine(settings: Settings | None = None) -> AsyncEngine:
    runtime_settings = settings or get_settings()
    return create_async_engine(runtime_settings.database_url, pool_pre_ping=True)


def create_session_factory(settings: Settings | None = None) -> async_sessionmaker[AsyncSession]:
    engine = create_engine(settings)
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    session_factory = create_session_factory()
    async with session_factory() as session:
        yield session

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from src.infra.db.settings import CockroachSettings


def create_session_factory(
    engine: AsyncEngine, settings: CockroachSettings
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=settings.expire_on_commit)

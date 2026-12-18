from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from src.infra.db.engine import create_engine
from src.infra.db.session import create_session_factory
from src.infra.db.settings import CockroachSettings


class DatabaseProvider(Provider):
    @provide(scope=Scope.APP)
    async def engine(self, settings: CockroachSettings) -> AsyncIterator[AsyncEngine]:
        engine = create_engine(settings.url)
        try:
            yield engine
        finally:
            await engine.dispose()

    @provide(scope=Scope.APP)
    def session_factory(self, engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
        return create_session_factory(engine)

    @provide(scope=Scope.REQUEST)
    async def session(
        self, factory: async_sessionmaker[AsyncSession]
    ) -> AsyncIterator[AsyncSession]:
        async with factory() as session:
            yield session

from sqlalchemy import URL
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from src.infra.db.settings import CockroachSettings


def create_database_url(settings: CockroachSettings) -> URL:
    return URL.create(
        "cockroachdb+asyncpg",
        host=settings.host,
        port=settings.port,
        database=settings.database,
        username=settings.user,
        password=settings.password,
    )


def create_engine(
    settings: CockroachSettings, *, url: URL | None = None
) -> AsyncEngine:
    return create_async_engine(
        url if url is not None else create_database_url(settings),
        pool_pre_ping=settings.pool_pre_ping,
        hide_parameters=settings.hide_parameters,
    )

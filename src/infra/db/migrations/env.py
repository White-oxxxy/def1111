import asyncio

import sqlalchemy as sa
from alembic import context
from sqlalchemy.dialects.postgresql import JSONB

from src.infra.config_loader import load_config
from src.infra.db.engine import create_database_url, create_engine
from src.infra.db.migrations.dialect import migration_url
from src.infra.db.models.base import BaseModel
from src.infra.db.settings import CockroachSettings


def compare_type(
    context, inspected_column, metadata_column, inspected_type, metadata_type
):
    if isinstance(inspected_type, sa.BigInteger) and type(metadata_type) is sa.Integer:
        return False
    if isinstance(inspected_type, sa.JSON) and isinstance(metadata_type, JSONB):
        return False
    return None


def run_migrations(connection: sa.Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=BaseModel.metadata,
        compare_type=compare_type,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    settings = load_config(CockroachSettings, "cockroach")
    engine = create_engine(settings, url=migration_url(create_database_url(settings)))
    try:
        async with engine.connect() as connection:
            await connection.run_sync(run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(
        dialect_name="cockroachdb+asyncpg",
        target_metadata=BaseModel.metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(run_online())

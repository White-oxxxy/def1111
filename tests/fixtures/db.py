import os
from collections.abc import AsyncIterator, Iterator
from uuid import uuid4

import pytest
from sqlalchemy import Table
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from src.infra.db.models.base import BaseModel


@pytest.fixture(scope="session")
def cockroach_url() -> Iterator[str]:
    if url := os.getenv("TEST_COCKROACH_URL"):
        if not url.startswith("cockroachdb+asyncpg://"):
            raise ValueError("Expected a CockroachDB asyncpg URL")
        yield url
        return

    database = (
        DockerContainer("cockroachdb/cockroach:v25.4.3")
        .with_command(
            "start-single-node --insecure --store=type=mem,size=1GiB --cache=128MiB --max-sql-memory=128MiB"
        )
        .with_exposed_ports(26257, 8080)
        .waiting_for(HttpWaitStrategy(8080, "/health?ready=1"))
    )
    with database:
        host = database.get_container_host_ip()
        port = database.get_exposed_port(26257)
        yield f"cockroachdb+asyncpg://root@{host}:{port}/defaultdb"


@pytest.fixture
def database_tables() -> list[Table]:
    return BaseModel.metadata.sorted_tables


@pytest.fixture
def database_schema() -> str:
    return f"test_{uuid4().hex}"


@pytest.fixture
async def session(
    cockroach_url: str,
    database_tables: list[Table],
    database_schema: str,
) -> AsyncIterator[AsyncSession]:
    schema = database_schema
    engine = create_async_engine(
        cockroach_url,
        connect_args={
            "server_settings": {"search_path": schema},
            "command_timeout": 10,
        },
    )

    try:
        async with engine.begin() as connection:
            await connection.exec_driver_sql(f"CREATE SCHEMA {schema}")

        try:
            async with engine.begin() as connection:
                await connection.run_sync(
                    BaseModel.metadata.create_all,
                    tables=database_tables,
                    checkfirst=False,
                )

            async with AsyncSession(engine) as db_session:
                yield db_session
        finally:
            async with engine.begin() as connection:
                await connection.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")
    finally:
        await engine.dispose()

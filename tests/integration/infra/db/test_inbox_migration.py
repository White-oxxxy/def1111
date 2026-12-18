from importlib.resources import files
from uuid import uuid4

import pytest
from sqlalchemy import Table, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

MIGRATION = (
    files("src.infra.db.migrations")
    .joinpath("legacy/004_inbox_subscriptions.sql")
    .read_text()
)


@pytest.fixture
def database_tables() -> list[Table]:
    return []


async def test_existing_inbox_subscriptions(session: AsyncSession) -> None:
    event_id = uuid4()
    async with session.begin():
        await session.execute(
            text(
                """CREATE TABLE inbox (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    event_id UUID NOT NULL UNIQUE,
                    source_context STRING NOT NULL,
                    aggregate_type STRING NOT NULL,
                    aggregate_id STRING DEFAULT '1',
                    event_created_at TIMESTAMPTZ DEFAULT now(),
                    status STRING NOT NULL
                )"""
            )
        )
    async with session.begin():
        await session.execute(
            text(
                """INSERT INTO inbox (event_id, source_context, aggregate_type, status)
                   VALUES (:event_id, 'Collector', 'MediaCapture', 'PROCESSED'),
                          (gen_random_uuid(), 'Analytics', 'Message', 'PENDING')"""
            ),
            {"event_id": event_id},
        )

    for statement in MIGRATION.split(";"):
        if statement.strip():
            async with session.begin():
                await session.execute(text(statement))

    insert = text(
        """INSERT INTO inbox (subscription, event_id, source_context, aggregate_type, status)
           VALUES ('projection', :event_id, 'Analytics', 'Message', 'PENDING')"""
    )
    async with session.begin():
        result = await session.execute(text("SELECT subscription, status FROM inbox"))
        assert set(result) == {("command", "PROCESSED"), ("projection", "PENDING")}
        await session.execute(insert, {"event_id": event_id})

    with pytest.raises(IntegrityError):
        async with session.begin():
            await session.execute(insert, {"event_id": event_id})

from asyncio import CancelledError
from dataclasses import replace

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.uuid7 import uuid7_native
from src.domain.values.entity import EntityIdValue
from src.infra.adapters.inbox_outbox.message import MessageStatus
from src.infra.adapters.inbox_outbox.processors.outbox import OutboxProcessor
from src.infra.adapters.message_broker.exception import (
    EventSerializationException,
    SchemaRegistryUnavailableException,
)
from src.infra.db.models.outbox import OutboxMessageModel
from tests.fixtures.processors import Processors


async def test_temporary_failure_and_cancellation_allow_retry(
    processors: Processors,
) -> None:
    await processors.enqueue()
    processors.publish.side_effect = [
        SchemaRegistryUnavailableException(
            topic="test", event_name="EventDeletedIntegrationEvent"
        ),
        CancelledError(),
        None,
    ]

    with pytest.raises(SchemaRegistryUnavailableException):
        _ = await processors.publisher.process_next()

    with pytest.raises(CancelledError):
        _ = await processors.publisher.process_next()
    assert await processors.publisher.process_next() == MessageStatus.PUBLISHED


async def test_bad_event_is_failed(
    processors: Processors, caplog: pytest.LogCaptureFixture
) -> None:
    await processors.enqueue()
    processors.publish.side_effect = EventSerializationException(
        topic="test", event_name="EventDeletedIntegrationEvent"
    )
    assert await processors.publisher.process_next() == MessageStatus.FAILED
    assert await processors.publisher.process_next() is None
    assert (
        await processors.session.scalar(select(OutboxMessageModel.status))
        == MessageStatus.FAILED
    )
    assert (OutboxProcessor.__module__, "ERROR") in [
        (record.name, record.levelname) for record in caplog.records
    ]


async def test_parallel_outbox_workers_skip_locked_aggregate(
    processors: Processors,
) -> None:
    first = processors.event
    second = replace(first)
    independent = replace(first, aggregate_id=EntityIdValue(uuid7_native()))

    async with processors.manager.transaction():
        for event in (first, second, independent):
            await processors.outbox.add(event)

    async with processors.manager.transaction():
        assert (
            await processors.outbox.get_next_pending()
            == processors.domain.to_integration_event(first)
        )

        async with AsyncSession(processors.session.bind) as session, session.begin():
            worker = replace(processors.outbox, _session=session)
            assert (
                await worker.get_next_pending()
                == processors.domain.to_integration_event(independent)
            )
            assert await worker.get_next_pending() is None

        await processors.outbox.mark_as_published(first.id)

    async with processors.manager.transaction():
        assert (
            await processors.outbox.get_next_pending()
            == processors.domain.to_integration_event(second)
        )

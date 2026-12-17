from dataclasses import replace

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.uuid7 import uuid7_native
from src.infra.adapters.event_bus import EventBusAdapter
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.db.models.inbox import InboxMessageModel
from src.infra.db.models.outbox import OutboxMessageModel
from tests.fixtures.processors import Processors


async def test_inbox_rolls_back_handler_writes(
    processors: Processors, caplog: pytest.LogCaptureFixture
) -> None:
    async with processors.manager.transaction():
        await processors.inbox.add(
            processors.domain.to_integration_event(processors.event),
            subscription=InboxSubscription.COMMAND,
        )

    async def retry(_event: BaseIntegrationEvent) -> None:
        await EventBusAdapter(processors.outbox).publish(processors.event)
        raise RuntimeError("try again")

    async def reject(event: BaseIntegrationEvent) -> None:
        await EventBusAdapter(processors.outbox).publish(processors.event)
        raise InboxMessageRejectedException(event_id=event.event_id)

    with pytest.raises(RuntimeError, match="try again"):
        _ = await InboxProcessor(
            processors.inbox,
            processors.manager,
            retry,
            subscription=InboxSubscription.COMMAND,
        ).process_next()

    async with processors.manager.transaction():
        assert (
            await processors.session.scalar(select(InboxMessageModel.status))
            == MessageStatus.PENDING
        )
        assert (
            await processors.session.scalar(select(OutboxMessageModel.status)) is None
        )

    status = await InboxProcessor(
        processors.inbox,
        processors.manager,
        reject,
        subscription=InboxSubscription.COMMAND,
    ).process_next()
    assert status == MessageStatus.FAILED
    assert await processors.publisher.process_next() is None
    assert (
        await processors.session.scalar(select(InboxMessageModel.status))
        == MessageStatus.FAILED
    )
    assert (InboxProcessor.__module__, "WARNING") in [
        (record.name, record.levelname) for record in caplog.records
    ]


async def test_next_pending_skips_busy_aggregate(processors: Processors) -> None:
    inbox = processors.inbox
    command = InboxSubscription.COMMAND
    first = processors.domain.to_integration_event(processors.event)
    second = replace(first, event_id=uuid7_native())
    independent = replace(first, event_id=uuid7_native(), aggregate_id="other")

    async with processors.manager.transaction():
        await inbox.add(first, subscription=command)
        await inbox.add(second, subscription=command)
        await inbox.add(independent, subscription=command)

    async with processors.manager.transaction():
        assert await inbox.get_next_pending(subscription=command) == first
        assert await inbox.get_next_pending(subscription=command) == independent
        assert await inbox.get_next_pending(subscription=command) is None
        await inbox.mark_as_processed(first.event_id, subscription=command)
        assert await inbox.get_next_pending(subscription=command) == second


async def test_two_workers_preserve_aggregate_order(processors: Processors) -> None:
    inbox = processors.inbox
    command = InboxSubscription.COMMAND
    first = processors.domain.to_integration_event(processors.event)
    second = replace(first, event_id=uuid7_native())
    independent = replace(first, event_id=uuid7_native(), aggregate_id="other")

    async with processors.manager.transaction():
        for event in (first, second, independent):
            await inbox.add(event, subscription=command)

    async with processors.manager.transaction():
        assert await inbox.get_next_pending(subscription=command) == first

        async with AsyncSession(processors.session.bind) as session, session.begin():
            worker = replace(processors.inbox, _session=session)
            assert await worker.get_next_pending(subscription=command) == independent
            assert await worker.get_next_pending(subscription=command) is None

        await inbox.mark_as_processed(first.event_id, subscription=command)

    async with processors.manager.transaction():
        assert await inbox.get_next_pending(subscription=command) == second

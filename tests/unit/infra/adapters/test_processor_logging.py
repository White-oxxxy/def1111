import asyncio
from contextlib import nullcontext
from dataclasses import replace
from unittest.mock import AsyncMock, MagicMock

import pytest
from structlog.contextvars import get_contextvars

from src.application.ports.transactional_manager import TransactionalManager
from src.domain.uuid7 import uuid7_native
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.inbox_outbox.ports.inbox import Inbox
from src.infra.adapters.inbox_outbox.ports.outbox import Outbox
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.inbox_outbox.processors.outbox import OutboxProcessor
from src.infra.adapters.log.context import LogContext
from src.infra.adapters.message_broker.exception import MessagePublishException
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.port import MessageBroker
from src.infra.adapters.message_broker.routing import KafkaEventRouter


@pytest.fixture
def manager() -> MagicMock:
    manager = MagicMock(spec=TransactionalManager)
    manager.transaction.return_value = nullcontext()

    return manager


async def test_parallel_inbox_handlers_have_independent_contexts(
    event: EventDeletedIntegrationEvent,
    manager: MagicMock,
) -> None:
    other = replace(event, event_id=uuid7_native(), aggregate_id="456")
    inbox = AsyncMock(spec=Inbox)
    inbox.get_next_pending.side_effect = [event, other]
    ready = asyncio.Barrier(2)

    async def handle(current: BaseIntegrationEvent) -> None:
        await ready.wait()
        context = get_contextvars()
        assert context["event_id"] == current.event_id
        assert context["event_name"] == current.event_type
        assert context["aggregate_id"] == current.aggregate_id
        assert context["aggregate_type"] == current.aggregate_type
        assert context["aggregate_version"] == current.aggregate_version
        assert context["subscription"] == "command"
        assert context["trace_id"] == "outer"

    processor = InboxProcessor(
        inbox, manager, handle, subscription=InboxSubscription.COMMAND
    )

    async def process() -> None:
        assert await processor.process_next() == MessageStatus.PROCESSED
        assert get_contextvars() == {"trace_id": "outer"}

    with LogContext(trace_id="outer"):
        await asyncio.gather(process(), process())


async def test_outbox_preserves_event_context_on_retry_and_restores_outer_context(
    event: EventDeletedIntegrationEvent,
    manager: MagicMock,
) -> None:
    outbox = AsyncMock(spec=Outbox)
    outbox.get_next_pending.return_value = event
    broker = AsyncMock(spec=MessageBroker)
    error = MessagePublishException(message_id=uuid7_native(), topic="events")
    calls: list[dict[str, object]] = []

    async def publish(**kwargs: object) -> None:
        calls.append(get_contextvars())

        if len(calls) == 1:
            raise error

    broker.publish_message.side_effect = publish
    processor = OutboxProcessor(
        outbox,
        broker,
        manager,
        lambda current: ("events", current.aggregate_id),
    )

    with LogContext(event_id="outer"):
        with pytest.raises(MessagePublishException) as raised:
            await processor.process_next()

        assert raised.value is error
        assert get_contextvars() == {"event_id": "outer"}
        assert await processor.process_next() == MessageStatus.PUBLISHED
        assert get_contextvars() == {"event_id": "outer"}

    assert calls[0] == calls[1]
    assert calls[0]["event_id"] == event.event_id
    assert calls[0]["event_name"] == event.event_type
    assert calls[0]["aggregate_id"] == event.aggregate_id
    assert calls[0]["topic"] == "events"
    outbox.mark_as_published.assert_awaited_once_with(event_id=event.event_id)


async def test_invalid_key_fails_before_publication(
    event: EventDeletedIntegrationEvent,
    manager: MagicMock,
) -> None:
    outbox = AsyncMock(spec=Outbox)
    outbox.get_next_pending.return_value = replace(event, aggregate_id="")
    broker = AsyncMock(spec=MessageBroker)
    processor = OutboxProcessor(outbox, broker, manager, KafkaEventRouter().route)

    assert await processor.process_next() == MessageStatus.FAILED
    outbox.mark_as_failed.assert_awaited_once_with(event_id=event.event_id)
    broker.publish_message.assert_not_awaited()

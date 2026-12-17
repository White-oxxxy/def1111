import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from structlog.contextvars import get_contextvars

from src.application.ports.readers.message_feed.read_model import MessageReadModel
from src.domain.event.event import EventDeletedEvent
from src.domain.uuid7 import uuid7_native
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.entity import EntityIdValue
from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.event_bus import EventBusAdapter
from src.infra.adapters.inbox_outbox.adapters.inbox import SQLAlchemyInboxAdapter
from src.infra.adapters.inbox_outbox.adapters.outbox import SQLAlchemyOutboxAdapter
from src.infra.adapters.inbox_outbox.convertors.inbox import (
    IntegrationEventInboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.domain import (
    DomainEventOutboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.integration import (
    OutboxMessageIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.log.context import LogContext
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.s3.adapter import S3MediaStorageAdapter
from src.infra.adapters.s3.settings import S3Settings
from src.infra.adapters.transactional_manager.adapter import (
    SQLAlchemyTransactionalManagerAdapter,
)
from src.infra.convertors.message import MessageDocumentConvertor
from src.infra.db.convertors.inbox import InboxMessageModelConvertor
from src.infra.db.convertors.outbox import OutboxMessageModelConvertor
from src.infra.projections.message import (
    ElasticsearchMessageProjectionWriter,
    MessageIndex,
)


async def test_event_and_session_contexts_end_at_their_boundaries(
    event: EventDeletedIntegrationEvent,
    incoming: IntegrationEventInboxMessageConvertor,
    writer: DomainEventOutboxMessageConvertor,
    reader: OutboxMessageIntegrationEventConvertor,
) -> None:
    session = MagicMock(spec=AsyncSession)
    inbox = SQLAlchemyInboxAdapter(session, InboxMessageModelConvertor(), incoming)
    outbox = SQLAlchemyOutboxAdapter(
        session, OutboxMessageModelConvertor(), writer, reader
    )
    manager = SQLAlchemyTransactionalManagerAdapter(session)
    domain_event = EventDeletedEvent(
        aggregate_id=EntityIdValue(uuid7_native()),
        aggregate_version=AggregateVersion.initial(),
        deleted_event_id=uuid7_native(),
    )
    calls: list[dict[str, object]] = []

    async def capture() -> None:
        calls.append(get_contextvars())

    session.flush.side_effect = capture
    session.commit.side_effect = capture

    with LogContext(request_id="request"):
        await EventBusAdapter(outbox).publish(domain_event)
        await inbox.add(event, subscription=InboxSubscription.COMMAND)
        await manager.flush()
        await manager.commit()
        assert get_contextvars() == {"request_id": "request"}

    added, received, flushed, committed = calls
    assert added["operation"] == "outbox.add"
    assert added["event_id"] == domain_event.id
    assert added["aggregate_id"] == domain_event.aggregate_id.value
    assert received["operation"] == "inbox.add"
    assert received["event_id"] == event.event_id
    assert received["aggregate_id"] == event.aggregate_id
    assert flushed == {"operation": "transaction.flush", "request_id": "request"}
    assert committed == {"operation": "transaction.commit", "request_id": "request"}
    assert not get_contextvars()


async def test_projection_context_reaches_elasticsearch_on_failure() -> None:
    client = AsyncMock()
    projection = ElasticsearchMessageProjectionWriter(
        ElasticsearchAdapter(client),
        MessageIndex("messages"),
        MessageDocumentConvertor(),
    )
    message = MessageReadModel(
        guild_discord_id="g",
        channel_discord_id="c",
        message_discord_id="m",
        aggregate_version=3,
        sent_at=datetime.now(UTC),
        text="private",
    )
    error = RuntimeError()

    async def fail(**kwargs: object) -> None:
        context = get_contextvars()
        assert context["operation"] == "index"
        assert context["index"] == "messages"
        assert context["document_id"] == "g:m"
        assert context["channel_discord_id"] == "c"
        assert context["aggregate_version"] == 3
        assert context["trace_id"] == "trace"
        assert "private" not in str(context)
        raise error

    client.index.side_effect = fail

    with LogContext(operation="outer", trace_id="trace"):
        with pytest.raises(RuntimeError) as raised:
            await projection.save(message)

        assert raised.value is error
        assert get_contextvars() == {"operation": "outer", "trace_id": "trace"}


async def test_s3_restores_context_after_cancellation() -> None:
    client = AsyncMock()
    storage = S3MediaStorageAdapter(client, S3Settings(bucket="media"))

    async def cancel(**kwargs: object) -> None:
        assert get_contextvars() == {"operation": "download", "request_id": "request"}
        raise asyncio.CancelledError

    client.get_object.side_effect = cancel

    with LogContext(request_id="request"):
        with pytest.raises(asyncio.CancelledError):
            await storage.download("private-key")

        assert get_contextvars() == {"request_id": "request"}

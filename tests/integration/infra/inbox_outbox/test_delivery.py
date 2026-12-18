import asyncio
from dataclasses import dataclass
from unittest.mock import AsyncMock

from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from faststream.confluent import KafkaBroker, KafkaMessage
from sqlalchemy import select

from src.domain.event.event import EventDeletedEvent
from src.infra.adapters.event_bus import EventBusAdapter
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.inbox_outbox.processors.outbox import OutboxProcessor
from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.db.models.inbox import InboxMessageModel
from src.infra.db.models.outbox import OutboxMessageModel
from tests.fixtures.kafka import KafkaEndpoints
from tests.fixtures.processors import Processors


async def test_versioned_database_round_trip(processors: Processors) -> None:
    @dataclass(frozen=True, slots=True, kw_only=True)
    class DeletedV2(EventDeletedIntegrationEvent):
        event_version: int = 2

    processors.contracts.register(EventDeletedEvent, DeletedV2)

    async with processors.manager.transaction():
        await EventBusAdapter(processors.outbox).publish(processors.event)

    async with processors.manager.transaction():
        event = await processors.outbox.get_next_pending()
        assert isinstance(event, DeletedV2)
        assert event.event_version == 2
        await processors.inbox.add(event, subscription=InboxSubscription.COMMAND)

    async with processors.manager.transaction():
        assert (
            await processors.inbox.get_next_pending(
                subscription=InboxSubscription.COMMAND
            )
            == event
        )


async def test_publish_after_commit(processors: Processors) -> None:
    await processors.enqueue()
    sent: list[BaseIntegrationEvent] = []

    async def publish(key: str, queue_name: str, p_message: Message) -> None:
        assert queue_name == "test"
        assert key == str(processors.event.aggregate_id.value)
        assert isinstance(p_message.body, EventDeletedIntegrationEvent)
        assert p_message.body.deleted_event_id == processors.event.deleted_event_id
        assert p_message.body.event_id == processors.event.id
        assert p_message.body.accurate_at == processors.event.created_at
        assert (
            await processors.session.scalar(select(OutboxMessageModel.status))
            == MessageStatus.PROCESSING
        )
        sent.append(p_message.body)

    processors.publish.side_effect = publish
    assert await processors.publisher.process_next() == MessageStatus.PUBLISHED
    assert await processors.publisher.process_next() is None
    assert len(sent) == 1

    async with processors.manager.transaction():
        assert (
            await processors.session.scalar(select(OutboxMessageModel.status))
            == MessageStatus.PUBLISHED
        )
        assert (
            await processors.session.scalar(select(OutboxMessageModel.published_at))
            is not None
        )
        await processors.inbox.add(sent[0], subscription=InboxSubscription.COMMAND)
    received: list[BaseIntegrationEvent] = []

    async def handle(event: BaseIntegrationEvent) -> None:
        received.append(event)

    processor = InboxProcessor(
        processors.inbox,
        processors.manager,
        handle,
        subscription=InboxSubscription.COMMAND,
    )
    assert await processor.process_next() == MessageStatus.PROCESSED
    assert await processor.process_next() is None
    assert received == sent
    assert (
        await processors.session.scalar(select(InboxMessageModel.processed_at))
        is not None
    )


async def test_processors_with_kafka(
    kafka: KafkaEndpoints, processors: Processors
) -> None:
    await processors.enqueue()
    topic = "discord-analytics.processors-test"
    config = {"url": kafka.registry}
    result: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()
    broker = KafkaBroker(kafka.bootstrap)

    @broker.subscriber(
        topic,
        group_id=f"processors-{processors.event.id}",
        auto_offset_reset="earliest",
    )
    async def receive(message: KafkaMessage) -> None:
        raw = message.raw_message
        if isinstance(raw, tuple) or result.done():
            return
        if raw.key() == str(processors.event.aggregate_id.value).encode():
            result.set_result(message.body)

    async with (
        AsyncSchemaRegistryClient(config) as writer,
        AsyncSchemaRegistryClient(config) as reader,
        broker,
    ):
        await broker.start()
        publisher = OutboxProcessor(
            processors.outbox,
            FastStreamKafkaAdapter(broker, SchemaRegistryCodec(writer)),
            processors.manager,
            lambda event: (topic, event.aggregate_id),
        )
        assert await publisher.process_next() == MessageStatus.PUBLISHED
        data = await asyncio.wait_for(result, timeout=30)
        codec = SchemaRegistryCodec(reader, auto_register=False)
        received = await codec.decode(topic, data, EventDeletedIntegrationEvent)
        async with processors.manager.transaction():
            await processors.inbox.add(received, subscription=InboxSubscription.COMMAND)
    handle = AsyncMock()
    processor = InboxProcessor(
        processors.inbox,
        processors.manager,
        handle,
        subscription=InboxSubscription.COMMAND,
    )
    assert await processor.process_next() == MessageStatus.PROCESSED
    handle.assert_awaited_once_with(
        processors.domain.to_integration_event(processors.event)
    )

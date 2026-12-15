import asyncio
import os
from asyncio import CancelledError
from dataclasses import dataclass, replace
from functools import cached_property
from typing import override
from unittest import IsolatedAsyncioTestCase, skipUnless
from unittest.mock import AsyncMock

from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from faststream.confluent import KafkaBroker, KafkaMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from src.bootstrap.ioc.container import create_container
from src.domain.event.event import EventDeletedEvent
from src.domain.uuid7 import uuid7_native
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.entity import EntityIdValue
from src.infra.adapters.event_bus import EventBusAdapter
from src.infra.adapters.inbox_outbox.adapters.inbox import SQLAlchemyInboxAdapter
from src.infra.adapters.inbox_outbox.adapters.outbox import SQLAlchemyOutboxAdapter
from src.infra.adapters.inbox_outbox.convertors.contracts import IntegrationEventTypeMap
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.inbox import (
    IntegrationEventInboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.domain import (
    DomainEventOutboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.integration import (
    OutboxMessageIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.inbox_outbox.message import MessageStatus
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.inbox_outbox.processors.outbox import OutboxProcessor
from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.exception import (
    EventSerializationException,
    SchemaRegistryUnavailableException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.port import MessageBroker
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.adapters.transactional_manager.adapter import (
    SQLAlchemyTransactionalManagerAdapter,
)
from src.infra.db.convertors.inbox import InboxMessageModelConvertor
from src.infra.db.convertors.outbox import OutboxMessageModelConvertor
from src.infra.db.models.base import BaseModel
from src.infra.db.models.inbox import InboxMessageModel
from src.infra.db.models.outbox import OutboxMessageModel


class ProcessorTests(IsolatedAsyncioTestCase):
    @cached_property
    def engine(self) -> AsyncEngine:
        return create_async_engine("sqlite+aiosqlite://")

    @cached_property
    def session(self) -> AsyncSession:
        return AsyncSession(self.engine)

    @cached_property
    def manager(self) -> SQLAlchemyTransactionalManagerAdapter:
        return SQLAlchemyTransactionalManagerAdapter(self.session)

    @cached_property
    def inbox(self) -> SQLAlchemyInboxAdapter:
        return SQLAlchemyInboxAdapter(
            self.session,
            InboxMessageModelConvertor(),
            self.incoming,
        )

    @cached_property
    def outbox(self) -> SQLAlchemyOutboxAdapter:
        return SQLAlchemyOutboxAdapter(
            self.session,
            OutboxMessageModelConvertor(),
            self.writer,
            self.reader,
        )

    @cached_property
    def event(self) -> EventDeletedEvent:
        return EventDeletedEvent(
            aggregate_id=EntityIdValue(uuid7_native()),
            aggregate_version=AggregateVersion.initial(),
            deleted_event_id=uuid7_native(),
        )

    @cached_property
    def publish(self) -> AsyncMock:
        return AsyncMock()

    @cached_property
    def broker(self) -> MessageBroker:
        broker = AsyncMock(spec=MessageBroker)
        broker.publish_message = self.publish

        return broker

    @cached_property
    def publisher(self) -> OutboxProcessor:
        return OutboxProcessor(
            self.outbox,
            self.broker,
            self.manager,
            lambda event: ("test", event.aggregate_id),
        )

    @override
    async def asyncSetUp(self) -> None:
        container = create_container()
        self.addAsyncCleanup(container.close)
        self.contracts = await container.get(IntegrationEventTypeMap)
        self.domain = await container.get(DomainEventIntegrationEventConvertor)
        self.writer = await container.get(DomainEventOutboxMessageConvertor)
        self.reader = await container.get(OutboxMessageIntegrationEventConvertor)
        self.incoming = await container.get(IntegrationEventInboxMessageConvertor)
        self.addAsyncCleanup(self.engine.dispose)
        self.addAsyncCleanup(self.session.close)

        async with self.engine.begin() as connection:
            await connection.run_sync(BaseModel.metadata.create_all)

    async def enqueue(self) -> None:
        async with self.manager.transaction():
            await EventBusAdapter(self.outbox).publish(self.event)

    async def test_versioned_database_round_trip(self) -> None:
        @dataclass(frozen=True, slots=True, kw_only=True)
        class DeletedV2(EventDeletedIntegrationEvent):
            event_version: int = 2

        self.contracts.register(EventDeletedEvent, DeletedV2)
        async with self.manager.transaction():
            await EventBusAdapter(self.outbox).publish(self.event)

        async with self.manager.transaction():
            event = await self.outbox.get_next_pending()
            assert isinstance(event, DeletedV2)
            self.assertEqual(event.event_version, 2)
            await self.inbox.add(event)

        async with self.manager.transaction():
            self.assertEqual(await self.inbox.get_next_pending(), event)

    async def test_publish_after_commit(self) -> None:
        await self.enqueue()
        sent: list[BaseIntegrationEvent] = []

        async def publish(key: str, queue_name: str, p_message: Message) -> None:
            self.assertEqual(queue_name, "test")
            self.assertEqual(key, str(self.event.aggregate_id.value))
            assert isinstance(p_message.body, EventDeletedIntegrationEvent)
            self.assertEqual(
                p_message.body.deleted_event_id, self.event.deleted_event_id
            )
            self.assertEqual(p_message.body.event_id, self.event.id)
            self.assertEqual(p_message.body.accurate_at, self.event.created_at)
            self.assertEqual(
                await self.session.scalar(select(OutboxMessageModel.status)),
                MessageStatus.PROCESSING,
            )
            sent.append(p_message.body)

        self.publish.side_effect = publish
        self.assertEqual(await self.publisher.process_next(), MessageStatus.PUBLISHED)
        self.assertIsNone(await self.publisher.process_next())
        self.assertEqual(len(sent), 1)

        async with self.manager.transaction():
            self.assertEqual(
                await self.session.scalar(select(OutboxMessageModel.status)),
                MessageStatus.PUBLISHED,
            )
            self.assertIsNotNone(
                await self.session.scalar(select(OutboxMessageModel.published_at))
            )
            await self.inbox.add(sent[0])

        received: list[BaseIntegrationEvent] = []

        async def handle(event: BaseIntegrationEvent) -> None:
            received.append(event)

        processor = InboxProcessor(self.inbox, self.manager, handle)
        self.assertEqual(await processor.process_next(), MessageStatus.PROCESSED)
        self.assertIsNone(await processor.process_next())
        self.assertEqual(received, sent)
        self.assertIsNotNone(
            await self.session.scalar(select(InboxMessageModel.processed_at))
        )

    async def test_temporary_failure_and_cancellation_allow_retry(self) -> None:
        await self.enqueue()
        self.publish.side_effect = [
            SchemaRegistryUnavailableException(
                topic="test", event_name="EventDeletedIntegrationEvent"
            ),
            CancelledError(),
            None,
        ]

        with self.assertRaises(SchemaRegistryUnavailableException):
            _ = await self.publisher.process_next()

        with self.assertRaises(CancelledError):
            _ = await self.publisher.process_next()

        self.assertEqual(await self.publisher.process_next(), MessageStatus.PUBLISHED)

    async def test_bad_event_is_failed(self) -> None:
        await self.enqueue()
        self.publish.side_effect = EventSerializationException(
            topic="test",
            event_name="EventDeletedIntegrationEvent",
        )

        with self.assertLogs(OutboxProcessor.__module__, level="ERROR"):
            self.assertEqual(await self.publisher.process_next(), MessageStatus.FAILED)

        self.assertIsNone(await self.publisher.process_next())
        self.assertEqual(
            await self.session.scalar(select(OutboxMessageModel.status)),
            MessageStatus.FAILED,
        )

    async def test_inbox_rolls_back_handler_writes(self) -> None:
        async with self.manager.transaction():
            await self.inbox.add(self.domain.to_integration_event(self.event))

        async def retry(_event: BaseIntegrationEvent) -> None:
            await EventBusAdapter(self.outbox).publish(self.event)
            raise RuntimeError("try again")

        async def reject(event: BaseIntegrationEvent) -> None:
            await EventBusAdapter(self.outbox).publish(self.event)
            raise InboxMessageRejectedException(event_id=event.event_id)

        with self.assertRaises(RuntimeError):
            _ = await InboxProcessor(self.inbox, self.manager, retry).process_next()

        with self.assertLogs(InboxProcessor.__module__, level="WARNING"):
            status = await InboxProcessor(
                self.inbox, self.manager, reject
            ).process_next()

        self.assertEqual(status, MessageStatus.FAILED)
        self.assertIsNone(await self.publisher.process_next())
        self.assertEqual(
            await self.session.scalar(select(InboxMessageModel.status)),
            MessageStatus.FAILED,
        )

    async def test_next_pending_skips_busy_aggregate(self) -> None:
        first = self.domain.to_integration_event(self.event)
        second = replace(first, event_id=uuid7_native())
        independent = replace(first, event_id=uuid7_native(), aggregate_id="other")

        async with self.manager.transaction():
            await self.inbox.add(first)
            await self.inbox.add(second)
            await self.inbox.add(independent)

        async with self.manager.transaction():
            self.assertEqual(await self.inbox.get_next_pending(), first)
            self.assertEqual(await self.inbox.get_next_pending(), independent)
            self.assertIsNone(await self.inbox.get_next_pending())
            await self.inbox.mark_as_processed(first.event_id)
            self.assertEqual(await self.inbox.get_next_pending(), second)

    @skipUnless(os.getenv("RUN_KAFKA_E2E") == "1", "Requires Kafka and Schema Registry")
    async def test_processors_with_kafka(self) -> None:
        await self.enqueue()

        topic = "def1111.processors-test"
        config = {"url": os.getenv("SCHEMA_REGISTRY_URL", "http://127.0.0.1:8081")}
        result: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()
        broker = KafkaBroker(os.getenv("KAFKA_BOOTSTRAP_SERVERS", "127.0.0.1:9092"))

        @broker.subscriber(
            topic,
            group_id=f"processors-{self.event.id}",
            auto_offset_reset="earliest",
        )
        async def receive(message: KafkaMessage) -> None:
            raw = message.raw_message

            if isinstance(raw, tuple) or result.done():
                return

            if raw.key() == str(self.event.aggregate_id.value).encode():
                result.set_result(message.body)

        async with (
            AsyncSchemaRegistryClient(config) as writer,
            AsyncSchemaRegistryClient(config) as reader,
            broker,
        ):
            await broker.start()

            publisher = OutboxProcessor(
                self.outbox,
                FastStreamKafkaAdapter(broker, SchemaRegistryCodec(writer)),
                self.manager,
                lambda event: (topic, event.aggregate_id),
            )

            self.assertEqual(await publisher.process_next(), MessageStatus.PUBLISHED)

            data = await asyncio.wait_for(result, timeout=30)
            codec = SchemaRegistryCodec(reader, auto_register=False)
            received = await codec.decode(topic, data, EventDeletedIntegrationEvent)

            async with self.manager.transaction():
                await self.inbox.add(received)

        handle = AsyncMock()
        processor = InboxProcessor(self.inbox, self.manager, handle)

        self.assertEqual(await processor.process_next(), MessageStatus.PROCESSED)
        handle.assert_awaited_once_with(self.domain.to_integration_event(self.event))

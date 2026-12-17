from dataclasses import dataclass
from functools import cached_property
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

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
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.inbox_outbox.processors.outbox import OutboxProcessor
from src.infra.adapters.media_files.handler import MediaStagedHandler
from src.infra.adapters.message_broker.port import MessageBroker
from src.infra.adapters.transactional_manager.adapter import (
    SQLAlchemyTransactionalManagerAdapter,
)
from src.infra.db.convertors.inbox import InboxMessageModelConvertor
from src.infra.db.convertors.outbox import OutboxMessageModelConvertor
from src.infra.projections.handler import AnalyticsProjectionHandler


@dataclass
class Processors:
    session: AsyncSession
    contracts: IntegrationEventTypeMap
    domain: DomainEventIntegrationEventConvertor
    incoming: IntegrationEventInboxMessageConvertor
    writer: DomainEventOutboxMessageConvertor
    reader: OutboxMessageIntegrationEventConvertor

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

    def media_inbox(self, handler: MediaStagedHandler) -> InboxProcessor:
        return InboxProcessor(
            self.inbox,
            self.manager,
            handler.handle,
            subscription=InboxSubscription.COMMAND,
        )

    def projection_inbox(self, handler: AnalyticsProjectionHandler) -> InboxProcessor:
        return InboxProcessor(
            self.inbox,
            self.manager,
            handler,
            subscription=InboxSubscription.PROJECTION,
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

    async def enqueue(self) -> None:
        async with self.manager.transaction():
            await EventBusAdapter(self.outbox).publish(self.event)


@pytest.fixture
def processors(
    session: AsyncSession,
    contracts: IntegrationEventTypeMap,
    domain: DomainEventIntegrationEventConvertor,
    incoming: IntegrationEventInboxMessageConvertor,
    writer: DomainEventOutboxMessageConvertor,
    reader: OutboxMessageIntegrationEventConvertor,
) -> Processors:
    return Processors(session, contracts, domain, incoming, writer, reader)

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from unittest.mock import DEFAULT, AsyncMock
from uuid import UUID, uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.command.message.observe_message_created.command import (
    ObserveMessageCreatedCommand,
)
from src.application.command.message.observe_message_created.handler import (
    ObserveMessageCreatedCommandHandler,
)
from src.application.command.message.observe_messages_bulk_deleted.command import (
    ObserveMessagesBulkDeletedCommand,
)
from src.application.command.message.observe_messages_bulk_deleted.handler import (
    ObserveMessagesBulkDeletedCommandHandler,
)
from src.application.ports.event_bus import EventBus
from src.application.ports.transactional_manager import TransactionalManager
from src.domain.event.message import MessageCreatedDomainEvent
from src.infra.adapters.inbox_outbox.convertors.contracts import IntegrationEventTypeMap
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.inbox_outbox.ports.inbox import Inbox
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.db.models.event_store import DomainEventModel
from src.infra.db.models.inbox import InboxMessageModel
from src.infra.db.models.outbox import OutboxMessageModel


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class CollectorObservation(BaseIntegrationEvent):
    source_context: str = "Collector"
    event_type: str = "message.observed"
    observation_id: UUID
    source: Literal["gateway"]
    guild_id: str
    channel_id: str
    message_id: str
    observed_at: datetime
    sent_at: datetime


async def test_external_observation_becomes_local_event(
    database_request: AsyncContainer,
    session: AsyncSession,
) -> None:
    manager = await database_request.get(TransactionalManager)
    inbox = await database_request.get(Inbox)
    contracts = await database_request.get(IntegrationEventTypeMap)
    contracts.register_incoming(CollectorObservation)
    now = datetime.now(UTC)
    incoming = CollectorObservation(
        aggregate_id=str(uuid4()),
        aggregate_type="DiscordObservation",
        observation_id=uuid4(),
        source="gateway",
        guild_id="11",
        channel_id="22",
        message_id="44",
        observed_at=now,
        sent_at=now,
    )

    async with manager.transaction():
        await inbox.add(incoming, subscription=InboxSubscription.COMMAND)

    handler = await database_request.get(ObserveMessageCreatedCommandHandler)

    async def dispatch(event: BaseIntegrationEvent) -> None:
        assert isinstance(event, CollectorObservation)
        await handler.handle(
            ObserveMessageCreatedCommand(
                observation_id=event.observation_id,
                source=event.source,
                guild_id=event.guild_id,
                channel_id=event.channel_id,
                message_id=event.message_id,
                observed_at=event.observed_at,
                sent_at=event.sent_at,
            )
        )

    processor = InboxProcessor(
        inbox,
        manager,
        dispatch,
        subscription=InboxSubscription.COMMAND,
    )
    assert await processor.process_next() == MessageStatus.PROCESSED
    assert await processor.process_next() is None

    stored = (await session.scalars(select(InboxMessageModel))).one()
    event = (await session.scalars(select(DomainEventModel))).one()
    outbox = (await session.scalars(select(OutboxMessageModel))).one()

    assert stored.event_id == incoming.event_id
    assert stored.status == MessageStatus.PROCESSED
    assert event.observation_id == incoming.observation_id
    assert str(event.aggregate_id) != incoming.aggregate_id
    assert event.event_id not in {incoming.event_id, incoming.observation_id}
    assert outbox.event_id == event.event_id
    assert outbox.event_type == MessageCreatedDomainEvent.event_name
    assert outbox.source_context == "Analytics"


async def test_bulk_delete_outbox_failure_leaves_inbox_pending(
    database_request: AsyncContainer,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @dataclass(
        frozen=True,
        slots=True,
        kw_only=True,
    )
    class BulkDeletion(BaseIntegrationEvent):
        source_context: str = "Collector"
        event_type: str = "messages.bulk_deleted"
        observation_id: UUID
        message_ids: tuple[str, ...]
        guild_id: str
        channel_id: str
        observed_at: datetime

    manager = await database_request.get(TransactionalManager)
    inbox = await database_request.get(Inbox)
    contracts = await database_request.get(IntegrationEventTypeMap)
    contracts.register_incoming(BulkDeletion)
    incoming = BulkDeletion(
        aggregate_id=str(uuid4()),
        aggregate_type="DiscordObservation",
        observation_id=uuid4(),
        message_ids=("3", "4"),
        guild_id="1",
        channel_id="2",
        observed_at=datetime.now(UTC),
    )
    async with manager.transaction():
        await inbox.add(incoming, subscription=InboxSubscription.COMMAND)

    handler = await database_request.get(ObserveMessagesBulkDeletedCommandHandler)
    bus = await database_request.get(EventBus)

    async def dispatch(event: BaseIntegrationEvent) -> None:
        assert isinstance(event, BulkDeletion)
        await handler.handle(
            ObserveMessagesBulkDeletedCommand(
                observation_id=event.observation_id,
                guild_id=event.guild_id,
                channel_id=event.channel_id,
                message_ids=event.message_ids,
                observed_at=event.observed_at,
            )
        )

    processor = InboxProcessor(
        inbox,
        manager,
        dispatch,
        subscription=InboxSubscription.COMMAND,
    )
    with monkeypatch.context() as patch:
        publish = AsyncMock(
            wraps=bus.publish, side_effect=[DEFAULT, RuntimeError("Outbox unavailable")]
        )
        patch.setattr(bus, "publish", publish)
        with pytest.raises(RuntimeError, match="Outbox unavailable"):
            await processor.process_next()

    async with session.begin():
        assert (
            await session.scalar(select(InboxMessageModel.status))
            == MessageStatus.PENDING
        )
        assert await session.scalar(select(DomainEventModel.event_id)) is None
        assert await session.scalar(select(OutboxMessageModel.event_id)) is None

    assert await processor.process_next() == MessageStatus.PROCESSED
    assert len((await session.scalars(select(OutboxMessageModel))).all()) == 4

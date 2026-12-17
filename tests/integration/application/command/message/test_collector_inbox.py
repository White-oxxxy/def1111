from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.command.message.observe_message_created.command import (
    ObserveMessageCreatedCommand,
)
from src.application.command.message.observe_message_created.handler import (
    ObserveMessageCreatedCommandHandler,
)
from src.domain.event.message import MessageCreatedDomainEvent
from src.infra.adapters.inbox_outbox.message import MessageStatus
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.db.models.event_store import DomainEventModel
from src.infra.db.models.inbox import InboxMessageModel
from src.infra.db.models.outbox import OutboxMessageModel
from tests.fixtures.processors import Processors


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
    processors: Processors,
    container: AsyncContainer,
    session: AsyncSession,
) -> None:
    processors.contracts.register_incoming(CollectorObservation)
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

    async with processors.manager.transaction():
        await processors.inbox.add(incoming)

    async with container(context={AsyncSession: session}) as request:
        handler = await request.get(ObserveMessageCreatedCommandHandler)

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

        processor = InboxProcessor(processors.inbox, processors.manager, dispatch)
        assert await processor.process_next() == MessageStatus.PROCESSED
        assert await processor.process_next() is None

    inbox = (await session.scalars(select(InboxMessageModel))).one()
    event = (await session.scalars(select(DomainEventModel))).one()
    outbox = (await session.scalars(select(OutboxMessageModel))).one()

    assert inbox.event_id == incoming.event_id
    assert inbox.status == MessageStatus.PROCESSED
    assert event.observation_id == incoming.observation_id
    assert str(event.aggregate_id) != incoming.aggregate_id
    assert event.event_id not in {incoming.event_id, incoming.observation_id}
    assert outbox.event_id == event.event_id
    assert outbox.event_type == MessageCreatedDomainEvent.event_name
    assert outbox.source_context == "Analytics"

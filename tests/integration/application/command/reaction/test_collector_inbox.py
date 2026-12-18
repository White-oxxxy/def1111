from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.transactional_manager import TransactionalManager
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.inbox_outbox.ports.inbox import Inbox
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.message_broker.integration_events.reaction_observation import (
    ReactionObservation,
)
from src.infra.adapters.observations.reaction import ReactionObservedHandler
from src.infra.db.models.event_store import DomainEventModel
from src.infra.db.models.outbox import OutboxMessageModel


async def test_reaction_observation_creates_one_local_event(
    database_request: AsyncContainer,
    session: AsyncSession,
    reaction_observation: ReactionObservation,
) -> None:
    manager = await database_request.get(TransactionalManager)
    inbox = await database_request.get(Inbox)
    handler = await database_request.get(ReactionObservedHandler)
    processor = InboxProcessor(
        inbox, manager, handler.handle, subscription=InboxSubscription.COMMAND
    )
    async with manager.transaction():
        await inbox.add(reaction_observation, subscription=InboxSubscription.COMMAND)

    assert await processor.process_next() == MessageStatus.PROCESSED
    assert await processor.process_next() is None
    event = (await session.scalars(select(DomainEventModel))).one()
    outbox = (await session.scalars(select(OutboxMessageModel))).one()
    expected = {
        "reaction.added": "analytics.reaction.added",
        "reaction.removed": "analytics.reaction.removed",
        "reaction.emoji_cleared": "analytics.reaction.emoji_cleared",
        "reaction.cleared": "analytics.reaction.cleared",
        "reaction.snapshot": "analytics.reaction.snapshot_recorded",
    }
    assert (
        event.event_type
        == outbox.event_type
        == expected[reaction_observation.event_type]
    )
    assert outbox.source_context == "Analytics"
    assert event.observation_id == reaction_observation.observation_id
    assert event.event_id == outbox.event_id != reaction_observation.event_id
    assert event.payload["occurred_at"] is None

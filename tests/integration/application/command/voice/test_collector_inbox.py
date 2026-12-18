from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.transactional_manager import TransactionalManager
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.inbox_outbox.ports.inbox import Inbox
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.message_broker.integration_events.voice_observation import (
    VoiceObservationInterruptedIntegrationEvent,
    VoiceStateObservedIntegrationEvent,
)
from src.infra.adapters.observations.voice import VoiceObservedHandler
from src.infra.db.models.event_store import DomainEventModel
from src.infra.db.models.outbox import OutboxMessageModel


async def test_voice_gap_and_reconciliation(
    database_request: AsyncContainer,
    session: AsyncSession,
    connected_voice: VoiceStateObservedIntegrationEvent,
) -> None:
    start = connected_voice
    gap_id = uuid4()
    resume_id = uuid4()
    exit_id = uuid4()
    gap = VoiceObservationInterruptedIntegrationEvent(
        aggregate_id=str(gap_id),
        observation_id=gap_id,
        observed_at=start.observed_at + timedelta(minutes=1),
        guild_id=start.guild_id,
        user_id=start.user_id,
        source="gateway",
    )
    resume = replace(
        start,
        event_id=uuid4(),
        observation_id=resume_id,
        aggregate_id=str(resume_id),
        source="reconciliation",
        observed_at=start.observed_at + timedelta(minutes=10),
    )
    leave = replace(
        start,
        event_id=uuid4(),
        observation_id=exit_id,
        aggregate_id=str(exit_id),
        connected=False,
        channel_id=None,
        flags=None,
        observed_at=start.observed_at + timedelta(minutes=12),
    )
    observations = (start, gap, resume, leave)
    expected = [
        "analytics.voice.channel_joined",
        "analytics.voice.channel_observation_interrupted",
        "analytics.voice.presence_reconciled",
        "analytics.voice.channel_left",
    ]
    manager = await database_request.get(TransactionalManager)
    inbox = await database_request.get(Inbox)
    handler = await database_request.get(VoiceObservedHandler)
    processor = InboxProcessor(
        inbox, manager, handler.handle, subscription=InboxSubscription.COMMAND
    )

    for observation in observations:
        async with manager.transaction():
            await inbox.add(observation, subscription=InboxSubscription.COMMAND)
        assert await processor.process_next() == MessageStatus.PROCESSED
    assert await processor.process_next() is None

    history = (
        await session.scalars(
            select(DomainEventModel).order_by(DomainEventModel.aggregate_version)
        )
    ).all()
    assert [item.event_type for item in history] == expected
    assert [item.observation_id for item in history] == [
        item.observation_id for item in observations
    ]
    assert all(item.payload["occurred_at"] is None for item in history)
    published = (await session.scalars(select(OutboxMessageModel))).all()
    assert {item.event_id for item in published} == {item.event_id for item in history}
    assert all(item.source_context == "Analytics" for item in published)

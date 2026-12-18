from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.transactional_manager import TransactionalManager
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.inbox_outbox.ports.inbox import Inbox
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.message_broker.integration_events.stage_observation import (
    StageDeletionObservedIntegrationEvent,
    StageInstanceObservedIntegrationEvent,
    StageUpdateObservedIntegrationEvent,
)
from src.infra.adapters.observations.stage import StageObservedHandler
from src.infra.db.models.event_store import DomainEventModel
from src.infra.db.models.outbox import OutboxMessageModel


@pytest.mark.parametrize("discovered", [False, True])
async def test_stage_lifecycle(
    database_request: AsyncContainer,
    session: AsyncSession,
    stage_instance: StageInstanceObservedIntegrationEvent,
    discovered: bool,
) -> None:
    start = (
        replace(stage_instance, source="reconciliation")
        if discovered
        else stage_instance
    )
    update_id = uuid4()
    end_id = uuid4()
    update = StageUpdateObservedIntegrationEvent(
        aggregate_id=str(update_id),
        observation_id=update_id,
        observed_at=start.observed_at + timedelta(minutes=1),
        guild_id=start.guild_id,
        channel_id=start.channel_id,
        stage_instance_id=start.stage_instance_id,
        source="gateway",
        topic="Вопросы",
    )
    end = StageDeletionObservedIntegrationEvent(
        aggregate_id=str(end_id),
        observation_id=end_id,
        observed_at=start.observed_at + timedelta(minutes=2),
        guild_id=start.guild_id,
        channel_id=start.channel_id,
        stage_instance_id=start.stage_instance_id,
        source="gateway",
    )
    observations = (start, update, end)
    expected = [
        "analytics.stage.instance_discovered"
        if discovered
        else "analytics.stage.instance_started",
        "analytics.stage.topic_changed",
        "analytics.stage.instance_ended",
    ]
    manager = await database_request.get(TransactionalManager)
    inbox = await database_request.get(Inbox)
    handler = await database_request.get(StageObservedHandler)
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

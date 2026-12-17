from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.command.stage.change_stage_topic.command import (
    ChangeStageTopicCommand,
)
from src.application.command.stage.change_stage_topic.handler import (
    ChangeStageTopicCommandHandler,
)
from src.application.command.stage.discover_stage_instance.command import (
    DiscoverStageInstanceCommand,
)
from src.application.command.stage.discover_stage_instance.handler import (
    DiscoverStageInstanceCommandHandler,
)
from src.application.command.stage.end_stage_instance.command import (
    EndStageInstanceCommand,
)
from src.application.command.stage.end_stage_instance.handler import (
    EndStageInstanceCommandHandler,
)
from src.application.command.stage.observe_stage_started.command import (
    ObserveStageStartedCommand,
)
from src.application.command.stage.observe_stage_started.exception import (
    ObservationIdentityConflictException,
)
from src.application.command.stage.observe_stage_started.handler import (
    ObserveStageStartedCommandHandler,
)
from src.domain.aggregates.stage.base import StageInstanceAggregate
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.infra.db.models.outbox import OutboxMessageModel


async def test_stage_late_start_and_separate_instances(
    scope: AsyncContainer, session: AsyncSession
) -> None:
    store = await scope.get(EventStore)
    discover = await scope.get(DiscoverStageInstanceCommandHandler)
    start = await scope.get(ObserveStageStartedCommandHandler)
    change = await scope.get(ChangeStageTopicCommandHandler)
    end = await scope.get(EndStageInstanceCommandHandler)
    now = datetime.now(UTC)
    ended = EndStageInstanceCommand(
        observation_id=uuid4(),
        guild_id="1",
        channel_id="2",
        stage_instance_id="3",
        observed_at=now,
    )
    started = ObserveStageStartedCommand(
        observation_id=uuid4(),
        guild_id="1",
        channel_id="2",
        stage_instance_id="3",
        observed_at=now,
        occurred_at=now - timedelta(hours=1),
        topic="First",
    )
    async with session.begin():
        await end.handle(ended)
        await start.handle(
            replace(
                started, observation_id=uuid4(), occurred_at=now + timedelta(minutes=1)
            )
        )
        await start.handle(started)
        await discover.handle(
            DiscoverStageInstanceCommand(
                observation_id=uuid4(),
                guild_id="1",
                channel_id="2",
                stage_instance_id="4",
                observed_at=now,
                topic="Second",
            )
        )
        topic = ChangeStageTopicCommand(
            observation_id=uuid4(),
            guild_id="1",
            channel_id="2",
            stage_instance_id="4",
            observed_at=now,
            topic="New topic",
        )
        await change.handle(topic)
        await change.handle(replace(topic, observation_id=uuid4()))
        await change.handle(
            replace(topic, observation_id=uuid4(), stage_instance_id="3")
        )

    with pytest.raises(ObservationIdentityConflictException):
        async with session.begin():
            await start.handle(replace(started, observation_id=uuid4(), channel_id="5"))

    key = StreamKey(aggregate_type=AggregateType.STAGE, guild_id="1", entity_id="3")
    first = await store.find_stream(key)
    second = await store.find_stream(replace(key, entity_id="4"))
    assert first is not None and second is not None and first != second
    closed = StageInstanceAggregate.rehydrate(await store.load(first))
    current = StageInstanceAggregate.rehydrate(await store.load(second))
    assert closed.started_at == started.occurred_at
    assert closed.ended_at == ended.observed_at
    assert current.topic is not None and current.topic.value == topic.topic
    assert current.ended_at is None
    assert len((await session.scalars(select(OutboxMessageModel))).all()) == 4

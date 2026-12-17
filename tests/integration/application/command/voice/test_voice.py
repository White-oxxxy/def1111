from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.command.voice.interrupt_voice_observation.command import (
    InterruptVoiceObservationCommand,
)
from src.application.command.voice.interrupt_voice_observation.handler import (
    InterruptVoiceObservationCommandHandler,
)
from src.application.command.voice.observe_voice_state.command import (
    ObserveVoiceStateCommand,
)
from src.application.command.voice.observe_voice_state.handler import (
    ObserveVoiceStateCommandHandler,
)
from src.application.command.voice.reconcile_voice_state.command import (
    ReconcileVoiceStateCommand,
)
from src.application.command.voice.reconcile_voice_state.handler import (
    ReconcileVoiceStateCommandHandler,
)
from src.domain.aggregates.voice.base import VoiceAggregate
from src.domain.event.voice import (
    VoiceChannelJoinedDomainEvent,
    VoiceChannelLeftDomainEvent,
    VoiceChannelMovedDomainEvent,
    VoiceChannelObservationInterruptedDomainEvent,
    VoiceFlagsChangedDomainEvent,
    VoicePresenceDiscoveredDomainEvent,
    VoicePresenceReconciledDomainEvent,
)
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.domain.values.voice.base import VoiceFlagsValue
from src.infra.db.models.outbox import OutboxMessageModel


async def test_voice_changes_and_gap(
    scope: AsyncContainer, session: AsyncSession
) -> None:
    store = await scope.get(EventStore)
    observe = await scope.get(ObserveVoiceStateCommandHandler)
    interrupt = await scope.get(InterruptVoiceObservationCommandHandler)
    reconcile = await scope.get(ReconcileVoiceStateCommandHandler)
    start = datetime.now(UTC)
    key = StreamKey(aggregate_type=AggregateType.VOICE, guild_id="1", entity_id="2")
    gap = InterruptVoiceObservationCommand(
        observation_id=uuid4(),
        guild_id="1",
        user_id="2",
        observed_at=start + timedelta(minutes=3),
    )
    initial = ReconcileVoiceStateCommand(
        observation_id=uuid4(),
        guild_id="1",
        user_id="2",
        observed_at=start,
        channel_id="3",
        flags=VoiceFlagsValue(),
    )
    change = ObserveVoiceStateCommand(
        observation_id=uuid4(),
        guild_id="1",
        user_id="2",
        observed_at=start + timedelta(minutes=1),
        channel_id="4",
        flags=VoiceFlagsValue(),
    )
    async with session.begin():
        await interrupt.handle(gap)
        assert await store.find_stream(key) is None
        await reconcile.handle(initial)
        await observe.handle(change)
        await observe.handle(replace(change, observation_id=uuid4()))
        await observe.handle(
            replace(
                change,
                observation_id=uuid4(),
                observed_at=start + timedelta(minutes=2),
                flags=VoiceFlagsValue(muted=True),
            )
        )
        await interrupt.handle(gap)
        await interrupt.handle(replace(gap, observation_id=uuid4()))

    async with session.begin():
        await reconcile.handle(
            replace(
                initial,
                observation_id=uuid4(),
                observed_at=start + timedelta(minutes=5),
            )
        )
        await observe.handle(
            replace(
                change,
                observation_id=uuid4(),
                observed_at=start + timedelta(minutes=6),
                channel_id=None,
                flags=None,
            )
        )
        await observe.handle(
            replace(
                change, observation_id=uuid4(), observed_at=start + timedelta(minutes=7)
            )
        )

    stream_id = await store.find_stream(key)
    assert stream_id is not None
    events = await store.load(stream_id)
    assert [type(event) for event in events] == [
        VoicePresenceDiscoveredDomainEvent,
        VoiceChannelMovedDomainEvent,
        VoiceFlagsChangedDomainEvent,
        VoiceChannelObservationInterruptedDomainEvent,
        VoicePresenceReconciledDomainEvent,
        VoiceChannelLeftDomainEvent,
        VoiceChannelJoinedDomainEvent,
    ]
    assert VoiceAggregate.rehydrate(events).loaded_version.value == 7
    assert {event.id for event in events} == set(
        await session.scalars(select(OutboxMessageModel.event_id))
    )

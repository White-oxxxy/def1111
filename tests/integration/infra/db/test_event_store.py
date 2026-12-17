import asyncio
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import delete, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDeletedDomainEvent,
)
from src.domain.event.reaction import ReactionAddedDomainEvent
from src.domain.event.stage import StageInstanceStartedDomainEvent
from src.domain.event.voice import VoiceChannelJoinedDomainEvent
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.domain.event_store.exception import (
    CorruptedStreamException,
    InvalidEventBatchException,
    OptimisticLockException,
    StreamNotFoundException,
)
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.entity import EntityIdValue
from src.infra.adapters.event_bus import EventBusAdapter
from src.infra.adapters.event_store.exception import EventStoreIntegrityException
from src.infra.db.convertors.event_store import AggregateStreamModelConvertor
from src.infra.db.models.event_store import DomainEventModel
from src.infra.db.models.outbox import OutboxMessageModel
from tests.factories.events import make_event
from tests.fixtures.processors import Processors

MESSAGE = StreamKey(
    aggregate_type=AggregateType.MESSAGE,
    guild_id="11",
    entity_id="44",
)


@pytest.fixture
async def store(
    container: AsyncContainer,
    session: AsyncSession,
) -> AsyncIterator[EventStore]:
    async with container(context={AsyncSession: session}) as request:
        yield await request.get(EventStore)


async def test_stream_identity(store: EventStore) -> None:
    assert await store.find_stream(MESSAGE) is None

    with pytest.raises(StreamNotFoundException):
        await store.load(EntityIdValue(uuid4()))

    stream_id = await store.get_or_create_stream(MESSAGE)
    assert await store.get_or_create_stream(MESSAGE) == stream_id
    assert await store.find_stream(MESSAGE) == stream_id
    assert await store.load(stream_id) == []
    assert await store.get_current_agg_version(stream_id) == AggregateVersion.initial()

    for key in (
        StreamKey(
            aggregate_type=AggregateType.REACTIONS, guild_id="11", entity_id="44"
        ),
        StreamKey(aggregate_type=AggregateType.MESSAGE, guild_id="22", entity_id="44"),
    ):
        assert await store.get_or_create_stream(key) != stream_id


@pytest.mark.parametrize(
    "event_type",
    [
        MessageCreatedDomainEvent,
        ReactionAddedDomainEvent,
        VoiceChannelJoinedDomainEvent,
        StageInstanceStartedDomainEvent,
    ],
)
async def test_save_activity(
    store: EventStore,
    session: AsyncSession,
    event_type: type[ActivityDomainEvent],
) -> None:
    event = make_event(event_type)
    key = AggregateStreamModelConvertor.key_from_event(event)
    event.aggregate_id = await store.get_or_create_stream(key)
    event.aggregate_version = AggregateVersion(1)
    observation_id = uuid4()

    await store.save(
        [event],
        expected_version=AggregateVersion.initial(),
        observation_id=observation_id,
    )
    await session.commit()

    assert await store.load(event.aggregate_id) == [event]
    assert (
        await session.scalar(select(DomainEventModel.observation_id)) == observation_id
    )


async def test_rehydrate_and_detect_missing_version(
    store: EventStore,
    session: AsyncSession,
) -> None:
    stream_id = await store.get_or_create_stream(MESSAGE)
    message = MessageAggregate(id=stream_id)
    created = make_event(MessageCreatedDomainEvent)
    deleted = make_event(MessageDeletedDomainEvent)
    created.aggregate_id = deleted.aggregate_id = stream_id
    created.created_at, deleted.created_at = deleted.created_at, created.created_at
    message.observe(created)
    message.observe(deleted)
    events = message.pull_events()
    await store.save(events, expected_version=message.loaded_version)
    await session.commit()

    history = await store.load(stream_id)
    assert history == [created, deleted]
    assert await store.load(stream_id, through_version=AggregateVersion(1)) == [created]
    restored = MessageAggregate.rehydrate(history)
    assert restored.loaded_version == AggregateVersion(2)
    assert restored.deleted_at == message.deleted_at

    await session.execute(
        delete(DomainEventModel).where(DomainEventModel.aggregate_version == 1)
    )
    with pytest.raises(CorruptedStreamException):
        await store.load(stream_id)

    with pytest.raises(CorruptedStreamException):
        await store.load(stream_id, through_version=AggregateVersion(1))


async def test_invalid_batch_leaves_version_unchanged(store: EventStore) -> None:
    stream_id = await store.get_or_create_stream(MESSAGE)
    created = make_event(MessageCreatedDomainEvent)
    created.aggregate_id = stream_id
    created.aggregate_version = AggregateVersion(1)
    deleted = make_event(MessageDeletedDomainEvent)
    deleted.aggregate_version = AggregateVersion(2)

    with pytest.raises(InvalidEventBatchException):
        await store.save(
            [created, deleted], expected_version=AggregateVersion.initial()
        )

    deleted.aggregate_id = stream_id
    deleted.aggregate_version = AggregateVersion(3)
    with pytest.raises(InvalidEventBatchException):
        await store.save(
            [created, deleted], expected_version=AggregateVersion.initial()
        )

    reaction = make_event(ReactionAddedDomainEvent)
    reaction.aggregate_id = stream_id
    reaction.aggregate_version = AggregateVersion(1)
    with pytest.raises(InvalidEventBatchException):
        await store.save([reaction], expected_version=AggregateVersion.initial())

    assert await store.load(stream_id) == []


async def test_atomic_rollback_with_outbox(
    store: EventStore,
    processors: Processors,
    session: AsyncSession,
) -> None:
    stream_id = await store.get_or_create_stream(MESSAGE)
    await session.commit()
    event = make_event(MessageCreatedDomainEvent)
    event.aggregate_id = stream_id
    event.aggregate_version = AggregateVersion(1)

    with pytest.raises(OptimisticLockException):
        async with processors.manager.transaction():
            await store.save([event], expected_version=AggregateVersion.initial())
            await EventBusAdapter(processors.outbox).publish(event)
            assert await session.scalar(select(OutboxMessageModel.event_id)) == event.id
            await store.save([event], expected_version=AggregateVersion.initial())

    assert await store.load(stream_id) == []
    assert await session.scalar(select(OutboxMessageModel.event_id)) is None


async def test_concurrent_append(
    container: AsyncContainer,
    store: EventStore,
    session: AsyncSession,
) -> None:
    stream_id = await store.get_or_create_stream(MESSAGE)
    await session.commit()
    barrier = asyncio.Barrier(2)

    async def append() -> bool:
        async with (
            AsyncSession(session.bind) as writer,
            container(context={AsyncSession: writer}) as request,
        ):
            repository = await request.get(EventStore)
            event = make_event(MessageCreatedDomainEvent)
            event.aggregate_id = stream_id
            event.aggregate_version = AggregateVersion(1)
            await barrier.wait()

            try:
                async with writer.begin():
                    await repository.save(
                        [event],
                        expected_version=AggregateVersion.initial(),
                    )

            except OptimisticLockException:
                return False

            except DBAPIError as err:
                if getattr(err.orig, "sqlstate", None) != "40001":
                    raise

                return False

            return True

    results = await asyncio.gather(append(), append())
    assert sum(results) == 1
    assert len(await store.load(stream_id)) == 1


async def test_duplicate_event_id_rolls_back_version(
    store: EventStore,
    session: AsyncSession,
) -> None:
    stream_id = await store.get_or_create_stream(MESSAGE)
    created = make_event(MessageCreatedDomainEvent)
    created.aggregate_id = stream_id
    created.aggregate_version = AggregateVersion(1)
    await store.save([created], expected_version=AggregateVersion.initial())
    await session.commit()

    deleted = make_event(MessageDeletedDomainEvent)
    deleted.aggregate_id = stream_id
    deleted.aggregate_version = AggregateVersion(2)
    original_id = deleted.id
    deleted.id = created.id

    with pytest.raises(EventStoreIntegrityException):
        async with session.begin():
            await store.save([deleted], expected_version=AggregateVersion(1))

    assert await store.load(stream_id) == [created]
    deleted.id = original_id
    await store.save([deleted], expected_version=AggregateVersion(1))
    assert await store.load(stream_id) == [created, deleted]

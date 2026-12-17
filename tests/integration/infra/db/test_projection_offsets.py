from dataclasses import replace

from dishka import AsyncContainer
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.projection_offsets import ProjectionKey, ProjectionOffsets
from src.domain.event.message import MessageCreatedDomainEvent
from src.infra.db.convertors.event_store import AggregateStreamModelConvertor
from tests.factories.events import make_event


async def test_offset_is_monotonic_and_scoped_by_generation(
    container: AsyncContainer,
    session: AsyncSession,
) -> None:
    event = make_event(MessageCreatedDomainEvent)
    key = ProjectionKey(
        projection="analytics",
        generation=1,
        aggregate_id=event.aggregate_id.value,
    )
    next_generation = replace(key, generation=2)
    async with container(context={AsyncSession: session}) as scope:
        offsets = await scope.get(ProjectionOffsets)
        async with session.begin():
            session.add(AggregateStreamModelConvertor.from_event(event))
            await session.flush()
            assert await offsets.get_for_update(key) is None
            await offsets.advance(key, 1)
            await offsets.advance(key, 3)

        async with session.begin():
            await offsets.advance(key, 2)
            assert await offsets.get_for_update(key) == 3
            assert await offsets.get_for_update(next_generation) is None
            await offsets.advance(next_generation, 1)
            assert await offsets.get_for_update(next_generation) == 1
            assert await offsets.get_for_update(key) == 3

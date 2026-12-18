from asyncio import sleep, timeout
from datetime import timedelta
from typing import Any

import pytest
from dishka import AsyncContainer
from elasticsearch import AsyncElasticsearch
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.media_storage.reference import MediaReference
from src.application.ports.readers.media_gallery.exception import MediaGalleryException
from src.application.projection.exception import IncompleteStreamException
from src.application.projection.message.handler import MessageProjectionHandler
from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDeletedDomainEvent,
)
from src.domain.event.reaction import (
    ReactionAddedDomainEvent,
    ReactionsClearedDomainEvent,
)
from src.domain.event.stage import StageInstanceEndedDomainEvent
from src.domain.event.voice import (
    VoiceChannelJoinedDomainEvent,
    VoiceChannelMovedDomainEvent,
)
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.channel import ChannelDiscordIdValue
from src.infra.adapters.elasticsearch.adapter import (
    ElasticsearchAdapter,
    ElasticsearchDocument,
)
from src.infra.adapters.elasticsearch.exception import ElasticsearchException
from src.infra.adapters.elasticsearch.settings import ElasticsearchIndex
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.db.convertors.domain_event import DomainEventModelConvertor
from src.infra.db.convertors.event_store import AggregateStreamModelConvertor
from src.infra.db.models.event_store import AggregateStreamModel
from src.infra.db.models.inbox import InboxMessageModel
from src.infra.db.models.projection import ProjectionOffsetModel
from src.infra.projections.handler import AnalyticsProjectionHandler
from src.infra.projections.indices import AnalyticsIndex
from tests.factories.events import make_event
from tests.fixtures.processors import Processors


async def enqueue(
    processors: Processors,
    container: AsyncContainer,
    *events: ActivityDomainEvent,
) -> None:
    convertor = await container.get(DomainEventModelConvertor)

    for position, event in enumerate(events, 1):
        event.aggregate_id = events[0].aggregate_id
        event.aggregate_version = AggregateVersion(position)

    async with processors.manager.transaction():
        processors.session.add(AggregateStreamModelConvertor.from_event(events[-1]))
        await processors.session.flush()
        processors.session.add_all([convertor.to_orm(event) for event in events])
        await processors.inbox.add(
            processors.domain.to_integration_event(events[-1]),
            subscription=InboxSubscription.PROJECTION,
        )


async def retry_pending(processor: InboxProcessor) -> MessageStatus:
    async with timeout(5):
        while True:
            status = await processor.process_next()
            if status is not None:
                return status

            await sleep(0.05)


async def test_retry_after_indexing(
    processors: Processors,
    container: AsyncContainer,
    message_index: str,
    analytics_prefix: str,
) -> None:
    session = processors.session
    event = make_event(MessageCreatedDomainEvent)
    await enqueue(processors, container, event)
    client = await container.get(AsyncElasticsearch)

    async with container(context={AsyncSession: session}) as request:
        handler = await request.get(AnalyticsProjectionHandler)

        async def fail_after_write(notification: BaseIntegrationEvent) -> None:
            await handler(notification)
            raise RuntimeError("interrupted")

        interrupted = InboxProcessor(
            processors.inbox,
            processors.manager,
            fail_after_write,
            subscription=InboxSubscription.PROJECTION,
        )
        with pytest.raises(RuntimeError, match="interrupted"):
            await interrupted.process_next()

        async with processors.manager.transaction():
            assert await session.scalar(select(ProjectionOffsetModel)) is None
            assert (
                await session.scalar(select(InboxMessageModel.status))
                == MessageStatus.PENDING
            )

        first = await client.get(index=message_index, id="11:44")
        assert first["_source"]["text"] == "Привет"
        assert first["_version"] == 2

        processor = processors.projection_inbox(handler)
        assert await retry_pending(processor) == MessageStatus.PROCESSED
        assert await processor.process_next() is None

    assert await session.scalar(select(ProjectionOffsetModel.last_version)) == 1
    assert (
        await session.scalar(select(InboxMessageModel.status))
        == MessageStatus.PROCESSED
    )
    result = await client.get(index=message_index, id="11:44")
    assert result["_version"] == first["_version"]
    gallery = await client.get(
        index=AnalyticsIndex.MEDIA.index_name(analytics_prefix).name, id="11:44"
    )
    ref = MediaReference(
        guild_id="11", message_id="44", source="attachment", media_id="321"
    )
    assert gallery["_source"]["media"][0]["file_id"] == str(ref.file_id)
    assert "https://" not in str(gallery["_source"])
    assert "https://" not in str(result["_source"])


async def test_replay_missing_versions_and_stale_delivery(
    processors: Processors,
    container: AsyncContainer,
    analytics_prefix: str,
    message_index: str,
) -> None:
    created = make_event(MessageCreatedDomainEvent)
    deleted = make_event(MessageDeletedDomainEvent)
    added = make_event(ReactionAddedDomainEvent)
    cleared = make_event(ReactionsClearedDomainEvent)
    joined = make_event(VoiceChannelJoinedDomainEvent)
    moved = make_event(VoiceChannelMovedDomainEvent)
    moved.previous_channel_discord_id = joined.channel_discord_id
    moved.channel_discord_id = ChannelDiscordIdValue("33")
    moved.observed_at = joined.observed_at + timedelta(seconds=5)
    ended = make_event(StageInstanceEndedDomainEvent)
    await enqueue(processors, container, created, deleted)
    await enqueue(processors, container, added, cleared)
    await enqueue(processors, container, joined, moved)
    await enqueue(processors, container, ended)

    async with container(context={AsyncSession: processors.session}) as request:
        handler = await request.get(AnalyticsProjectionHandler)
        processor = processors.projection_inbox(handler)

        for _ in range(4):
            assert await processor.process_next() == MessageStatus.PROCESSED

        async with processors.manager.transaction():
            await processors.inbox.add(
                processors.domain.to_integration_event(created),
                subscription=InboxSubscription.PROJECTION,
            )

        assert await processor.process_next() == MessageStatus.PROCESSED

        messages = await request.get(MessageProjectionHandler)
        await messages.handle([created])

    client = await container.get(AsyncElasticsearch)

    async def get(index: AnalyticsIndex, key: object) -> dict[str, Any]:
        return (
            await client.get(index=index.index_name(analytics_prefix).name, id=str(key))
        )["_source"]

    assert (await get(AnalyticsIndex.ACTIVITY, created.id))["participants"] == []
    message = (await client.get(index=message_index, id="11:44"))["_source"]
    assert message["deleted"] and message["text"] is None and message["media"] is None
    assert (await get(AnalyticsIndex.MEDIA, "11:44"))["media"] is None
    assert (await get(AnalyticsIndex.REACTION_HISTORY, added.id))["action"] == "ADD"
    assert (await get(AnalyticsIndex.REACTION_HISTORY, cleared.id))[
        "action"
    ] == "CLEAR_ALL"
    assert (await get(AnalyticsIndex.ACTIVE_REACTIONS, "11:44"))["reactions"] == []
    first = await get(AnalyticsIndex.VOICE_SESSIONS, joined.id)
    second = await get(AnalyticsIndex.VOICE_SESSIONS, moved.id)
    assert first["end_at"] == second["start_at"]
    assert second["end_at"] is None
    segment = await get(AnalyticsIndex.VOICE_SEGMENTS, joined.id)
    assert segment["end_at"] == first["end_at"]
    assert segment["flags"]["muted"]
    stage = await get(AnalyticsIndex.STAGE, ended.aggregate_id.value)
    assert stage["ended_at"] and stage["started_at"] is None


async def test_partial_failure_keeps_previous_offset(
    processors: Processors,
    container: AsyncContainer,
    analytics_prefix: str,
    message_index: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created = make_event(MessageCreatedDomainEvent)
    deleted = make_event(MessageDeletedDomainEvent)
    deleted.aggregate_id = created.aggregate_id
    deleted.aggregate_version = AggregateVersion(2)
    session = processors.session
    await enqueue(processors, container, created)
    client = await container.get(AsyncElasticsearch)
    adapter = await container.get(ElasticsearchAdapter)
    convertor = await container.get(DomainEventModelConvertor)

    async with container(context={AsyncSession: session}) as request:
        handler = await request.get(AnalyticsProjectionHandler)
        processor = processors.projection_inbox(handler)
        assert await processor.process_next() == MessageStatus.PROCESSED

        async with processors.manager.transaction():
            stream = await session.get(AggregateStreamModel, created.aggregate_id.value)
            assert stream is not None
            stream.current_version = 2
            session.add(convertor.to_orm(deleted))
            await processors.inbox.add(
                processors.domain.to_integration_event(deleted),
                subscription=InboxSubscription.PROJECTION,
            )

        original = adapter.index
        gallery = AnalyticsIndex.MEDIA.index_name(analytics_prefix)

        async def fail_gallery(
            index: ElasticsearchIndex, document: ElasticsearchDocument
        ) -> None:
            if index == gallery:
                raise ElasticsearchException()

            await original(index, document)

        with monkeypatch.context() as patch:
            patch.setattr(adapter, "index", fail_gallery)
            with pytest.raises(MediaGalleryException):
                await processor.process_next()

        async with processors.manager.transaction():
            assert await session.scalar(select(ProjectionOffsetModel.last_version)) == 1
            status = await session.scalar(
                select(InboxMessageModel.status).where(
                    InboxMessageModel.event_id == deleted.id
                )
            )
            assert status == MessageStatus.PENDING

        assert (await client.get(index=message_index, id="11:44"))["_source"]["deleted"]
        assert (await client.get(index=gallery.name, id="11:44"))["_source"]["media"]
        assert await retry_pending(processor) == MessageStatus.PROCESSED

    assert await session.scalar(select(ProjectionOffsetModel.last_version)) == 2
    assert (await client.get(index=gallery.name, id="11:44"))["_source"][
        "media"
    ] is None


@pytest.mark.usefixtures("analytics_prefix")
async def test_missing_event_keeps_inbox_pending(
    processors: Processors,
    container: AsyncContainer,
    message_index: str,
) -> None:
    created = make_event(MessageCreatedDomainEvent)
    created.aggregate_version = AggregateVersion(1)
    session = processors.session
    convertor = await container.get(DomainEventModelConvertor)
    client = await container.get(AsyncElasticsearch)

    async with processors.manager.transaction():
        session.add(AggregateStreamModelConvertor.from_event(created))
        await processors.inbox.add(
            processors.domain.to_integration_event(created),
            subscription=InboxSubscription.PROJECTION,
        )

    async with container(context={AsyncSession: session}) as request:
        handler = await request.get(AnalyticsProjectionHandler)
        processor = processors.projection_inbox(handler)
        with pytest.raises(IncompleteStreamException):
            await processor.process_next()

        async with processors.manager.transaction():
            assert (
                await session.scalar(select(InboxMessageModel.status))
                == MessageStatus.PENDING
            )
            assert await session.scalar(select(ProjectionOffsetModel)) is None
            session.add(convertor.to_orm(created))

        assert not await client.exists(index=message_index, id="11:44")
        assert await retry_pending(processor) == MessageStatus.PROCESSED

    assert await session.scalar(select(ProjectionOffsetModel.last_version)) == 1

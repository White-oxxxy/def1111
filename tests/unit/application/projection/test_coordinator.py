import logging
from dataclasses import replace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from src.application.ports.projection_offsets import ProjectionKey, ProjectionOffsets
from src.application.ports.readers.activity_timeline.projection_writer import (
    ActivityTimelineProjectionWriter,
)
from src.application.ports.readers.media_gallery.projection_writer import (
    MediaGalleryProjectionWriter,
)
from src.application.ports.readers.message_feed.projection_writer import (
    MessageProjectionWriter,
)
from src.application.projection.activity import ActivityEventConvertor
from src.application.projection.coordinator import (
    ProjectionCoordinator,
    ProjectionNotification,
)
from src.application.projection.exception import (
    IncompleteStreamException,
    InvalidProjectionNotificationException,
)
from src.application.projection.message.convertor import MessageReadModelConvertor
from src.application.projection.message.gallery import MessageGalleryConvertor
from src.application.projection.message.handler import MessageProjectionHandler
from src.application.projection.message.policy import MessageVisibilityPolicy
from src.application.projection.message.validator import MessageProjectionValidator
from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDeletedDomainEvent,
)
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.domain.event_store.exception import (
    CorruptedStreamException,
    StreamNotFoundException,
)
from src.domain.values.aggregate import AggregateVersion
from tests.factories.events import make_event


@pytest.fixture
def notification() -> ProjectionNotification:
    event = make_event(MessageCreatedDomainEvent)

    return ProjectionNotification(
        event_id=event.id,
        event_type=event.type.value,
        aggregate_id=event.aggregate_id,
        version=AggregateVersion(1),
        stream_key=StreamKey(
            aggregate_type=AggregateType.MESSAGE,
            guild_id=event.guild_discord_id.value,
            entity_id=event.message_discord_id.value,
        ),
    )


@pytest.fixture
def store(notification: ProjectionNotification) -> AsyncMock:
    store = AsyncMock(spec=EventStore)
    store.find_stream.return_value = notification.aggregate_id
    event = make_event(MessageCreatedDomainEvent)
    event.id = notification.event_id
    event.aggregate_id = notification.aggregate_id
    event.aggregate_version = notification.version
    store.load.return_value = [event]

    return store


@pytest.fixture
def offsets() -> AsyncMock:
    offsets = AsyncMock(spec=ProjectionOffsets)
    offsets.get_for_update.return_value = None

    return offsets


@pytest.fixture
def messages() -> AsyncMock:
    return AsyncMock(spec=MessageProjectionWriter)


@pytest.fixture
def activity() -> AsyncMock:
    return AsyncMock(spec=ActivityTimelineProjectionWriter)


@pytest.fixture
def coordinator(
    store: AsyncMock,
    offsets: AsyncMock,
    messages: AsyncMock,
    activity: AsyncMock,
) -> ProjectionCoordinator:
    handler = MessageProjectionHandler(
        _activity_convertor=ActivityEventConvertor(),
        _message_convertor=MessageReadModelConvertor(),
        _gallery_convertor=MessageGalleryConvertor(),
        _visibility=MessageVisibilityPolicy(),
        _message_validator=MessageProjectionValidator(),
        _messages=messages,
        _activity=activity,
        _gallery=AsyncMock(spec=MediaGalleryProjectionWriter),
    )

    return ProjectionCoordinator(
        _event_store=store,
        _offsets=offsets,
        _handlers={AggregateType.MESSAGE: handler},
    )


async def test_new_history_only_and_stale_delivery(
    coordinator: ProjectionCoordinator,
    store: AsyncMock,
    offsets: AsyncMock,
    messages: AsyncMock,
    activity: AsyncMock,
    notification: ProjectionNotification,
    caplog: pytest.LogCaptureFixture,
) -> None:
    deleted = make_event(MessageDeletedDomainEvent)
    deleted.aggregate_id = notification.aggregate_id
    deleted.aggregate_version = AggregateVersion(2)
    store.load.return_value.append(deleted)
    offsets.get_for_update.return_value = 1
    target = replace(
        notification,
        event_id=deleted.id,
        event_type=deleted.type.value,
        version=deleted.aggregate_version,
    )
    position = ProjectionKey(
        projection="analytics", generation=1, aggregate_id=deleted.aggregate_id.value
    )
    with caplog.at_level(logging.INFO, logger=ProjectionCoordinator.__module__):
        await coordinator.handle(target)
        offsets.get_for_update.return_value = 2
        await coordinator.handle(notification)

    store.load.assert_awaited_once_with(
        target.aggregate_id, through_version=target.version
    )
    assert messages.save.await_args.args[0].deleted
    messages.save.assert_awaited_once()
    activity.save.assert_awaited_once()
    assert activity.save.await_args.args[0].event_id == deleted.id
    offsets.advance.assert_awaited_once_with(position, 2)
    results = [
        (
            vars(record)["handler_name"],
            vars(record)["operation"],
            vars(record)["outcome"],
        )
        for record in caplog.records
        if record.name == ProjectionCoordinator.__module__
    ]
    assert results == [
        ("MessageProjectionHandler", "projection.handle", "completed"),
        ("MessageProjectionHandler", "projection.handle", "unchanged"),
    ]


async def test_mismatched_event_cannot_advance_offset(
    coordinator: ProjectionCoordinator,
    notification: ProjectionNotification,
    messages: AsyncMock,
    offsets: AsyncMock,
) -> None:
    for invalid in (
        replace(notification, event_id=uuid4()),
        replace(notification, event_type="analytics.message.deleted"),
    ):
        with pytest.raises(InvalidProjectionNotificationException):
            await coordinator.handle(invalid)

    messages.save.assert_not_awaited()
    offsets.advance.assert_not_awaited()


async def test_missing_or_corrupted_stream_can_be_retried(
    coordinator: ProjectionCoordinator,
    notification: ProjectionNotification,
    store: AsyncMock,
    offsets: AsyncMock,
    messages: AsyncMock,
) -> None:
    store.find_stream.return_value = None
    store.get_current_agg_version.side_effect = StreamNotFoundException()
    with pytest.raises(IncompleteStreamException):
        await coordinator.handle(notification)

    store.find_stream.return_value = notification.aggregate_id
    store.load.side_effect = CorruptedStreamException()
    with pytest.raises(IncompleteStreamException):
        await coordinator.handle(notification)

    messages.save.assert_not_awaited()
    offsets.advance.assert_not_awaited()

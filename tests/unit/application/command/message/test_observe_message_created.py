import asyncio
import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from structlog.contextvars import bound_contextvars, get_contextvars

from src.application.command.exception import CommandHandlerException
from src.application.command.message.exception import CommandHandlerMessageException
from src.application.command.message.observe_message_created.command import (
    ObserveMessageCreatedCommand,
)
from src.application.command.message.observe_message_created.exception import (
    InvalidObservationException,
    ObservationIdentityConflictException,
    ObserveMessageCreatedCommandHandlerException,
)
from src.application.command.message.observe_message_created.handler import (
    ObserveMessageCreatedCommandHandler,
)
from src.application.ports.event_bus import EventBus
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDiscoveredInHistoryDomainEvent,
)
from src.domain.event.reaction import ReactionAddedDomainEvent
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.domain.event_store.exception import OptimisticLockException
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.entity import EntityIdValue
from src.domain.values.message.base import MessageContentValue, MessageTextValue
from src.infra.adapters.log.constants import LogType
from tests.factories.events import make_event


@pytest.fixture
def command() -> ObserveMessageCreatedCommand:
    now = datetime.now(UTC)

    return ObserveMessageCreatedCommand(
        observation_id=uuid4(),
        guild_id="11",
        channel_id="22",
        message_id="44",
        sent_at=now,
        occurred_at=now,
        observed_at=now,
        author_id="55",
        webhook_id="66",
        content=MessageContentValue(text=MessageTextValue("Привет"), media=()),
    )


@pytest.fixture
def store() -> AsyncMock:
    store = AsyncMock(spec=EventStore)
    store.get_or_create_stream.return_value = EntityIdValue(uuid4())
    store.find_stream.return_value = None
    store.load.return_value = []
    store.has_observation.return_value = False

    return store


@pytest.fixture
def bus() -> AsyncMock:
    return AsyncMock(spec=EventBus)


@pytest.fixture
def handler(store: AsyncMock, bus: AsyncMock) -> ObserveMessageCreatedCommandHandler:
    return ObserveMessageCreatedCommandHandler(
        _event_store=store,
        _event_bus=bus,
    )


async def test_save_and_publish_created_event(
    handler: ObserveMessageCreatedCommandHandler,
    command: ObserveMessageCreatedCommand,
    store: AsyncMock,
    bus: AsyncMock,
) -> None:
    await handler.handle(command)

    key = StreamKey(aggregate_type=AggregateType.MESSAGE, guild_id="11", entity_id="44")
    store.get_or_create_stream.assert_awaited_once_with(key)
    store.find_stream.assert_awaited_once_with(
        replace(key, aggregate_type=AggregateType.REACTIONS)
    )
    store.load.assert_awaited_once_with(store.get_or_create_stream.return_value)
    event = bus.publish.await_args.kwargs["event"]
    bus.publish.assert_awaited_once_with(event=event)
    store.save.assert_awaited_once_with(
        [event],
        expected_version=AggregateVersion.initial(),
        observation_id=command.observation_id,
    )
    assert isinstance(event, MessageCreatedDomainEvent)
    assert event.aggregate_id == store.get_or_create_stream.return_value
    assert event.aggregate_version == AggregateVersion(1)
    assert event.guild_discord_id.value == command.guild_id
    assert event.channel_discord_id.value == command.channel_id
    assert event.message_discord_id.value == command.message_id
    assert event.author_discord_id is not None
    assert event.author_discord_id.value == command.author_id
    assert event.webhook_discord_id is not None
    assert event.webhook_discord_id.value == command.webhook_id
    assert event.content == command.content
    assert event.observed_at == command.observed_at
    assert event.occurred_at == command.occurred_at
    assert event.sent_at == command.sent_at
    assert "Привет" not in repr(command)


async def test_late_creation_enriches_import_without_overwriting_edit(
    handler: ObserveMessageCreatedCommandHandler,
    command: ObserveMessageCreatedCommand,
    store: AsyncMock,
    bus: AsyncMock,
) -> None:
    imported = make_event(MessageDiscoveredInHistoryDomainEvent)
    imported.aggregate_id = store.get_or_create_stream.return_value
    imported.aggregate_version = AggregateVersion(1)
    imported.author_discord_id = None
    imported.sent_at = command.sent_at
    imported.edited_at = command.sent_at + timedelta(minutes=1)
    imported.content = MessageContentValue(text=MessageTextValue("Правка"))
    store.load.return_value = [imported]

    await handler.handle(command)

    event = bus.publish.await_args.kwargs["event"]
    store.save.assert_awaited_once_with(
        [event],
        expected_version=AggregateVersion(1),
        observation_id=command.observation_id,
    )
    restored = MessageAggregate.rehydrate([imported, event])
    assert restored.author_discord_id == event.author_discord_id
    assert restored.content is not None
    assert restored.content.text == imported.content.text
    assert restored.content.media == ()


@pytest.mark.parametrize("reaction_first", [False, True])
async def test_conflicting_channel_rejects_observation(
    handler: ObserveMessageCreatedCommandHandler,
    command: ObserveMessageCreatedCommand,
    store: AsyncMock,
    bus: AsyncMock,
    reaction_first: bool,
) -> None:
    if reaction_first:
        reaction = make_event(ReactionAddedDomainEvent)
        reaction.channel_discord_id = ChannelDiscordIdValue("99")
        store.find_stream.return_value = reaction.aggregate_id
        store.load.side_effect = [[], [reaction]]
    else:
        created = make_event(MessageCreatedDomainEvent)
        created.aggregate_id = store.get_or_create_stream.return_value
        created.aggregate_version = AggregateVersion(1)
        created.channel_discord_id = ChannelDiscordIdValue("99")
        store.load.return_value = [created]

    with pytest.raises(ObservationIdentityConflictException):
        await handler.handle(command)

    store.save.assert_not_awaited()
    bus.publish.assert_not_awaited()


async def test_conflict_prevents_publication(
    handler: ObserveMessageCreatedCommandHandler,
    command: ObserveMessageCreatedCommand,
    store: AsyncMock,
    bus: AsyncMock,
) -> None:
    store.save.side_effect = OptimisticLockException()

    with pytest.raises(OptimisticLockException):
        await handler.handle(command)

    bus.publish.assert_not_awaited()


def test_invalid_observation(command: ObserveMessageCreatedCommand) -> None:
    with pytest.raises(InvalidObservationException):
        replace(command, channel_id=" ")

    with pytest.raises(InvalidObservationException):
        replace(command, observed_at=command.observed_at.replace(tzinfo=None))

    with pytest.raises(InvalidObservationException):
        replace(command, edited_at=command.sent_at - timedelta(seconds=1))


@pytest.mark.parametrize(
    "error_type",
    [InvalidObservationException, ObservationIdentityConflictException],
)
def test_message_command_exception_hierarchy(
    error_type: type[CommandHandlerException],
) -> None:
    error = error_type()

    assert isinstance(error, ObserveMessageCreatedCommandHandlerException)
    assert isinstance(error, CommandHandlerMessageException)
    assert isinstance(error, CommandHandlerException)


async def test_handler_logs_each_attempt_once(
    handler: ObserveMessageCreatedCommandHandler,
    command: ObserveMessageCreatedCommand,
    store: AsyncMock,
    bus: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger=type(handler).__module__)

    with bound_contextvars(operation="inbox.process", event_id=uuid4()):
        outer = get_contextvars()
        await handler.handle(command)
        store.load.return_value = [bus.publish.await_args.kwargs["event"]]
        await handler.handle(command)
        assert get_contextvars() == outer

    records = [
        record for record in caplog.records if record.name == type(handler).__module__
    ]
    assert [vars(record)["outcome"] for record in records] == ["completed", "unchanged"]
    for record in records:
        fields = vars(record)
        assert fields["log_type"] == LogType.ANALYTIC
        assert fields["operation"] == "command.handle"
        assert fields["handler_name"] == type(handler).__name__
        assert fields["observation_id"] == command.observation_id
        assert fields["guild_discord_id"] == command.guild_id
        assert fields["channel_discord_id"] == command.channel_id
        assert fields["message_discord_id"] == command.message_id
        assert fields["duration_ms"] >= 0
        assert "Привет" not in repr(fields)

    bus.publish.assert_awaited_once()


@pytest.mark.parametrize(
    ("error", "outcome"),
    [
        (RuntimeError("private input"), "failed"),
        (asyncio.CancelledError(), "cancelled"),
    ],
)
async def test_failed_attempt_preserves_error_and_restores_context(
    handler: ObserveMessageCreatedCommandHandler,
    command: ObserveMessageCreatedCommand,
    store: AsyncMock,
    caplog: pytest.LogCaptureFixture,
    error: BaseException,
    outcome: str,
) -> None:
    caplog.set_level(logging.INFO, logger=type(handler).__module__)
    store.save.side_effect = error

    with bound_contextvars(handler_name="outer", operation="inbox.process"):
        outer = get_contextvars()
        with pytest.raises(type(error)) as raised:
            await handler.handle(command)

        assert raised.value is error
        assert get_contextvars() == outer

    (record,) = [row for row in caplog.records if row.name == type(handler).__module__]
    fields = vars(record)
    assert fields["log_type"] == LogType.ANALYTIC
    assert fields["outcome"] == outcome
    assert fields["error_type"] == type(error).__name__
    assert record.exc_info is None
    assert "private input" not in repr(fields)

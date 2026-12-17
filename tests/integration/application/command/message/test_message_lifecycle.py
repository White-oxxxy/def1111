from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import DEFAULT, AsyncMock
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.command.message.import_message.command import ImportMessageCommand
from src.application.command.message.import_message.handler import (
    ImportMessageCommandHandler,
)
from src.application.command.message.observe_message_deleted.command import (
    ObserveMessageDeletedCommand,
)
from src.application.command.message.observe_message_deleted.handler import (
    ObserveMessageDeletedCommandHandler,
)
from src.application.command.message.observe_message_edited.command import (
    ObserveMessageEditedCommand,
)
from src.application.command.message.observe_message_edited.handler import (
    ObserveMessageEditedCommandHandler,
)
from src.application.command.message.observe_messages_bulk_deleted.command import (
    ObserveMessagesBulkDeletedCommand,
)
from src.application.command.message.observe_messages_bulk_deleted.handler import (
    ObserveMessagesBulkDeletedCommandHandler,
)
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.message import MessageDeletedDomainEvent
from src.domain.event.reaction import MessageReactionClosedDomainEvent
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.domain.event_store.exception import OptimisticLockException
from src.domain.values.message.base import MessageContentValue, MessageTextValue
from src.infra.db.models.event_store import AggregateStreamModel, DomainEventModel
from src.infra.db.models.outbox import OutboxMessageModel


async def test_import_preserves_fresh_edit_and_deletion(
    scope: AsyncContainer,
    session: AsyncSession,
) -> None:
    store = await scope.get(EventStore)
    edit = await scope.get(ObserveMessageEditedCommandHandler)
    ingest = await scope.get(ImportMessageCommandHandler)
    delete = await scope.get(ObserveMessageDeletedCommandHandler)
    now = datetime.now(UTC)
    edited = ObserveMessageEditedCommand(
        observation_id=uuid4(),
        guild_id="1",
        channel_id="2",
        message_id="3",
        observed_at=now,
        content=MessageContentValue(text=MessageTextValue("updated")),
    )
    imported = ImportMessageCommand(
        observation_id=uuid4(),
        guild_id="1",
        channel_id="2",
        message_id="3",
        author_id="4",
        observed_at=now,
        sent_at=now - timedelta(hours=1),
        content=MessageContentValue(text=MessageTextValue("old"), media=()),
    )
    deleted = ObserveMessageDeletedCommand(
        observation_id=uuid4(),
        guild_id="1",
        channel_id="2",
        message_id="3",
        observed_at=now,
    )
    async with session.begin():
        await edit.handle(edited)
        await ingest.handle(imported)
        await edit.handle(edited)

    async with session.begin():
        key = StreamKey(
            aggregate_type=AggregateType.MESSAGE, guild_id="1", entity_id="3"
        )
        stream_id = await store.find_stream(key)
        assert stream_id is not None
        message = MessageAggregate.rehydrate(await store.load(stream_id))
        assert message.content == MessageContentValue(
            text=MessageTextValue("updated"), media=()
        )
        assert message.sent_at == imported.sent_at
        assert message.loaded_version.value == 2

        await delete.handle(deleted)
        await delete.handle(replace(deleted, observation_id=uuid4()))
        await ingest.handle(replace(imported, observation_id=uuid4()))

    restored = MessageAggregate.rehydrate(await store.load(stream_id))
    assert restored.deleted_at == now
    assert restored.content is None
    assert restored.loaded_version.value == 3
    assert len((await session.scalars(select(OutboxMessageModel))).all()) == 4


async def test_bulk_delete_saves_each_stream_once(
    scope: AsyncContainer,
    session: AsyncSession,
) -> None:
    handler = await scope.get(ObserveMessagesBulkDeletedCommandHandler)
    command = ObserveMessagesBulkDeletedCommand(
        observation_id=uuid4(),
        guild_id="1",
        channel_id="2",
        message_ids=("4", "3", "4"),
        observed_at=datetime.now(UTC),
    )
    async with session.begin():
        await handler.handle(command)
    async with session.begin():
        await handler.handle(command)

    events = (await session.scalars(select(DomainEventModel))).all()
    assert len(events) == 4
    assert {event.observation_id for event in events} == {command.observation_id}
    assert {event.event_type for event in events} == {
        MessageDeletedDomainEvent.event_name,
        MessageReactionClosedDomainEvent.event_name,
    }
    assert {event.event_id for event in events} == set(
        await session.scalars(select(OutboxMessageModel.event_id))
    )


async def test_bulk_delete_conflict_rolls_back_whole_batch(
    scope: AsyncContainer,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = await scope.get(ObserveMessagesBulkDeletedCommandHandler)
    store = await scope.get(EventStore)
    command = ObserveMessagesBulkDeletedCommand(
        observation_id=uuid4(),
        guild_id="1",
        channel_id="2",
        message_ids=("3", "4"),
        observed_at=datetime.now(UTC),
    )
    save = store.save
    calls = AsyncMock(wraps=save)
    calls.side_effect = [DEFAULT, DEFAULT, OptimisticLockException()]
    monkeypatch.setattr(store, "save", calls)
    with pytest.raises(OptimisticLockException):
        async with session.begin():
            await handler.handle(command)

    assert await session.scalar(select(AggregateStreamModel.aggregate_id)) is None
    assert await session.scalar(select(DomainEventModel.event_id)) is None
    assert await session.scalar(select(OutboxMessageModel.event_id)) is None

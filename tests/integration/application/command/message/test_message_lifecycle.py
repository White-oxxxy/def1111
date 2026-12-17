from dataclasses import replace
from datetime import UTC, datetime, timedelta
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
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.domain.values.message.base import MessageContentValue, MessageTextValue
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

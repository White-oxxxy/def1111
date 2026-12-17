from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.command.message.observe_message_deleted.command import (
    ObserveMessageDeletedCommand,
)
from src.application.command.message.observe_message_deleted.handler import (
    ObserveMessageDeletedCommandHandler,
)
from src.application.command.reaction.clear_emoji_reactions.command import (
    ClearEmojiReactionsCommand,
)
from src.application.command.reaction.clear_emoji_reactions.handler import (
    ClearEmojiReactionsCommandHandler,
)
from src.application.command.reaction.clear_message_reactions.command import (
    ClearMessageReactionsCommand,
)
from src.application.command.reaction.clear_message_reactions.handler import (
    ClearMessageReactionsCommandHandler,
)
from src.application.command.reaction.observe_reaction_added.command import (
    ObserveReactionAddedCommand,
)
from src.application.command.reaction.observe_reaction_added.exception import (
    ObservationIdentityConflictException,
)
from src.application.command.reaction.observe_reaction_added.handler import (
    ObserveReactionAddedCommandHandler,
)
from src.application.command.reaction.observe_reaction_removed.command import (
    ObserveReactionRemovedCommand,
)
from src.application.command.reaction.observe_reaction_removed.handler import (
    ObserveReactionRemovedCommandHandler,
)
from src.application.command.reaction.record_reaction_snapshot.command import (
    RecordReactionSnapshotCommand,
)
from src.application.command.reaction.record_reaction_snapshot.handler import (
    RecordReactionSnapshotCommandHandler,
)
from src.domain.aggregates.reaction.base import MessageReactionAggregate
from src.domain.event.reaction import ReactionAddedDomainEvent
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.domain.values.reaction.base import (
    EmojiKeyValue,
    EmojiKind,
    ReactionKeyValue,
    ReactionType,
)
from src.domain.values.user import UserDiscordIdValue
from src.infra.db.models.outbox import OutboxMessageModel


async def test_reaction_history_snapshot_and_deletion(
    scope: AsyncContainer,
    session: AsyncSession,
) -> None:
    store = await scope.get(EventStore)
    add = await scope.get(ObserveReactionAddedCommandHandler)
    remove = await scope.get(ObserveReactionRemovedCommandHandler)
    snapshot = await scope.get(RecordReactionSnapshotCommandHandler)
    clear_emoji = await scope.get(ClearEmojiReactionsCommandHandler)
    clear_all = await scope.get(ClearMessageReactionsCommandHandler)
    delete = await scope.get(ObserveMessageDeletedCommandHandler)
    now = datetime.now(UTC)
    reaction = ReactionKeyValue(
        UserDiscordIdValue("5"),
        EmojiKeyValue(EmojiKind.UNICODE, "👍"),
        ReactionType.NORMAL,
    )
    other = replace(reaction, emoji_key=EmojiKeyValue(EmojiKind.CUSTOM, "99"))
    added = ObserveReactionAddedCommand(
        observation_id=uuid4(),
        guild_id="1",
        channel_id="2",
        message_id="3",
        observed_at=now,
        reaction=reaction,
        message_author_id="6",
    )
    async with session.begin():
        await add.handle(added)
        await remove.handle(
            ObserveReactionRemovedCommand(
                observation_id=uuid4(),
                guild_id="1",
                channel_id="2",
                message_id="3",
                observed_at=now,
                reaction=reaction,
            )
        )
        await add.handle(added)
        await add.handle(replace(added, observation_id=uuid4()))
        await snapshot.handle(
            RecordReactionSnapshotCommand(
                observation_id=uuid4(),
                guild_id="1",
                channel_id="2",
                message_id="3",
                observed_at=now,
                reactions=frozenset((reaction, other)),
            )
        )
        await clear_emoji.handle(
            ClearEmojiReactionsCommand(
                observation_id=uuid4(),
                guild_id="1",
                channel_id="2",
                message_id="3",
                observed_at=now,
                emoji_key=reaction.emoji_key,
            )
        )

    async with session.begin():
        key = StreamKey(
            aggregate_type=AggregateType.REACTIONS, guild_id="1", entity_id="3"
        )
        stream_id = await store.find_stream(key)
        assert stream_id is not None
        history = await store.load(stream_id)
        assert MessageReactionAggregate.rehydrate(history).active == {other}
        assert sum(isinstance(e, ReactionAddedDomainEvent) for e in history) == 2
        await clear_all.handle(
            ClearMessageReactionsCommand(
                observation_id=uuid4(),
                guild_id="1",
                channel_id="2",
                message_id="3",
                observed_at=now,
            )
        )
        assert not MessageReactionAggregate.rehydrate(
            await store.load(stream_id)
        ).active

    with pytest.raises(ObservationIdentityConflictException):
        async with session.begin():
            await add.handle(replace(added, channel_id="9", observation_id=uuid4()))

    async with session.begin():
        await delete.handle(
            ObserveMessageDeletedCommand(
                observation_id=uuid4(),
                guild_id="1",
                channel_id="2",
                message_id="3",
                observed_at=now,
            )
        )
        await add.handle(replace(added, observation_id=uuid4()))

    restored = MessageReactionAggregate.rehydrate(await store.load(stream_id))
    assert restored.closed
    assert not restored.active
    assert restored.loaded_version.value == 7
    assert len((await session.scalars(select(OutboxMessageModel))).all()) == 8

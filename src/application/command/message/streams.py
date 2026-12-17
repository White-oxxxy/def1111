from dataclasses import dataclass

from src.application.command.exception import CommandHandlerException
from src.application.command.observation import ObservationCommand, ObservationHandler
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.aggregates.reaction.base import MessageReactionAggregate
from src.domain.event.message import MessageDeletedDomainEvent
from src.domain.event.reaction import (
    MessageReactionClosedDomainEvent,
    ReactionDomainEvent,
)
from src.domain.event_store.base import AggregateType, StreamKey
from src.domain.event_store.exception import CorruptedStreamException
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue
from src.domain.values.user import UserDiscordIdValue


@dataclass(
    slots=True,
    kw_only=True,
)
class MessageStreamHandler[T: ObservationCommand](ObservationHandler[T]):
    async def _load_message(
        self,
        guild_id: str,
        channel_id: str,
        message_id: str,
        conflict: type[CommandHandlerException],
        *,
        check_reactions: bool = True,
    ) -> MessageAggregate:
        message = await self._load(
            StreamKey(
                aggregate_type=AggregateType.MESSAGE,
                guild_id=guild_id,
                entity_id=message_id,
            ),
            MessageAggregate,
        )
        self._check_channel(message, channel_id, conflict)

        if check_reactions:
            await self._check_reaction_channel(
                guild_id, channel_id, message_id, conflict
            )

        return message

    async def _open_reactions(
        self,
        guild_id: str,
        channel_id: str,
        message_id: str,
        conflict: type[CommandHandlerException],
    ) -> MessageReactionAggregate | None:
        key = StreamKey(
            aggregate_type=AggregateType.MESSAGE,
            guild_id=guild_id,
            entity_id=message_id,
        )
        aggregate_id = await self._event_store.find_stream(key)
        if aggregate_id is not None:
            history = await self._event_store.load(aggregate_id)
            if history:
                message = MessageAggregate.rehydrate(history)
                self._check_channel(message, channel_id, conflict)
                if message.deleted_at is not None:
                    return None

        reactions = await self._load_reactions(
            guild_id, channel_id, message_id, conflict
        )

        return None if reactions.closed else reactions

    @staticmethod
    def _check_channel(
        message: MessageAggregate,
        channel_id: str,
        conflict: type[CommandHandlerException],
    ) -> None:
        if (
            message.channel_discord_id is not None
            and message.channel_discord_id.value != channel_id
        ):
            raise conflict()

    async def _check_reaction_channel(
        self,
        guild_id: str,
        channel_id: str,
        message_id: str,
        conflict: type[CommandHandlerException],
    ) -> None:
        key = StreamKey(
            aggregate_type=AggregateType.REACTIONS,
            guild_id=guild_id,
            entity_id=message_id,
        )
        aggregate_id = await self._event_store.find_stream(key)
        if aggregate_id is None:
            return

        for event in await self._event_store.load(aggregate_id):
            if not isinstance(event, ReactionDomainEvent):
                raise CorruptedStreamException()

            if event.channel_discord_id.value != channel_id:
                raise conflict()

    async def _load_reactions(
        self,
        guild_id: str,
        channel_id: str,
        message_id: str,
        conflict: type[CommandHandlerException],
    ) -> MessageReactionAggregate:
        reactions = await self._load(
            StreamKey(
                aggregate_type=AggregateType.REACTIONS,
                guild_id=guild_id,
                entity_id=message_id,
            ),
            MessageReactionAggregate,
        )
        if (
            reactions.channel_discord_id is not None
            and reactions.channel_discord_id.value != channel_id
        ):
            raise conflict()

        return reactions

    async def _delete_messages(
        self,
        command: T,
        channel_id: str,
        message_ids: tuple[str, ...],
        conflict: type[CommandHandlerException],
        author_id: str | None = None,
    ) -> bool:
        ids = sorted(set(message_ids))
        messages: list[MessageAggregate] = []
        reactions: list[MessageReactionAggregate] = []
        guild = GuildDiscordIdValue(command.guild_id)
        channel = ChannelDiscordIdValue(channel_id)

        for message_id in ids:
            message = await self._load_message(
                command.guild_id,
                channel_id,
                message_id,
                conflict,
                check_reactions=False,
            )
            message.observe(
                MessageDeletedDomainEvent(
                    aggregate_id=message.id,
                    guild_discord_id=guild,
                    channel_discord_id=channel,
                    message_discord_id=MessageDiscordIdValue(message_id),
                    observed_at=command.observed_at,
                    occurred_at=command.occurred_at,
                    author_discord_id=UserDiscordIdValue(author_id)
                    if author_id
                    else None,
                )
            )
            messages.append(message)

        for message_id in ids:
            stream = await self._load_reactions(
                command.guild_id, channel_id, message_id, conflict
            )
            stream.observe(
                MessageReactionClosedDomainEvent(
                    aggregate_id=stream.id,
                    guild_discord_id=guild,
                    channel_discord_id=channel,
                    message_discord_id=MessageDiscordIdValue(message_id),
                    observed_at=command.observed_at,
                    occurred_at=command.occurred_at,
                )
            )
            reactions.append(stream)

        return await self._save_and_publish(
            command.observation_id, *messages, *reactions
        )

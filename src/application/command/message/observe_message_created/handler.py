import logging
from dataclasses import dataclass

from src.application.command.base import BaseCommandHandler
from src.application.command.message.observe_message_created.command import (
    ObserveMessageCreatedCommand,
)
from src.application.command.message.observe_message_created.exception import (
    ObservationIdentityConflictException,
)
from src.application.handler_log import HandlerLogContext
from src.application.ports.event_bus import EventBus
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.message import MessageCreatedDomainEvent
from src.domain.event.reaction import ReactionDomainEvent
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.domain.event_store.exception import CorruptedStreamException
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.webhook import WebhookDiscordIdValue

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class ObserveMessageCreatedCommandHandler(
    BaseCommandHandler[ObserveMessageCreatedCommand],
):
    _event_store: EventStore
    _event_bus: EventBus

    async def handle(self, command: ObserveMessageCreatedCommand) -> None:
        log_context = HandlerLogContext(
            logger=logger,
            handler_name=type(self).__name__,
            operation="command.handle",
            observation_id=command.observation_id,
            guild_discord_id=command.guild_id,
            channel_discord_id=command.channel_id,
            message_discord_id=command.message_id,
        )

        with log_context:
            key = StreamKey(
                aggregate_type=AggregateType.MESSAGE,
                guild_id=command.guild_id,
                entity_id=command.message_id,
            )
            aggregate_id = await self._event_store.get_or_create_stream(key)
            history = await self._event_store.load(aggregate_id)
            message = (
                MessageAggregate.rehydrate(history)
                if history
                else MessageAggregate(id=aggregate_id)
            )
            channel_id = ChannelDiscordIdValue(command.channel_id)

            if (
                message.channel_discord_id is not None
                and message.channel_discord_id != channel_id
            ):
                raise ObservationIdentityConflictException()

            await self._check_reaction_channel(command)

            event = MessageCreatedDomainEvent(
                aggregate_id=aggregate_id,
                guild_discord_id=GuildDiscordIdValue(command.guild_id),
                channel_discord_id=channel_id,
                message_discord_id=MessageDiscordIdValue(command.message_id),
                observed_at=command.observed_at,
                occurred_at=command.occurred_at,
                sent_at=command.sent_at,
                edited_at=command.edited_at,
                author_discord_id=(
                    UserDiscordIdValue(command.author_id)
                    if command.author_id is not None
                    else None
                ),
                webhook_discord_id=(
                    WebhookDiscordIdValue(command.webhook_id)
                    if command.webhook_id is not None
                    else None
                ),
                content=command.content,
            )
            message.observe(event)
            events = message.pull_events()

            if not events:
                log_context.unchanged = True

                return

            await self._event_store.save(
                events,
                expected_version=message.loaded_version,
                observation_id=command.observation_id,
            )

            for pending_event in events:
                await self._event_bus.publish(event=pending_event)

    async def _check_reaction_channel(
        self,
        command: ObserveMessageCreatedCommand,
    ) -> None:
        key = StreamKey(
            aggregate_type=AggregateType.REACTIONS,
            guild_id=command.guild_id,
            entity_id=command.message_id,
        )
        aggregate_id = await self._event_store.find_stream(key)

        if aggregate_id is None:
            return

        history = await self._event_store.load(aggregate_id)

        for event in history:
            if not isinstance(event, ReactionDomainEvent):
                raise CorruptedStreamException()

            if event.channel_discord_id.value != command.channel_id:
                raise ObservationIdentityConflictException()

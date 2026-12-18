import logging
from dataclasses import dataclass
from typing import override

from src.application.command.message.observe_message_created.command import (
    ObserveMessageCreatedCommand,
)
from src.application.command.message.observe_message_created.exception import (
    ObservationIdentityConflictException,
)
from src.application.command.message.streams import MessageStreamHandler
from src.domain.event.message import MessageCreatedDomainEvent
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
    MessageStreamHandler[ObserveMessageCreatedCommand],
):
    @override
    async def handle(self, command: ObserveMessageCreatedCommand) -> None:
        log_context = self._log_context(
            logger,
            command,
            channel_discord_id=command.channel_id,
            message_discord_id=command.message_id,
        )

        with log_context:
            message = await self._load_message(
                guild_id=command.guild_id,
                channel_id=command.channel_id,
                message_id=command.message_id,
                conflict=ObservationIdentityConflictException,
            )
            event = MessageCreatedDomainEvent(
                aggregate_id=message.id,
                guild_discord_id=GuildDiscordIdValue(command.guild_id),
                channel_discord_id=ChannelDiscordIdValue(command.channel_id),
                observed_at=command.observed_at,
                occurred_at=command.occurred_at,
                message_discord_id=MessageDiscordIdValue(command.message_id),
                author_discord_id=UserDiscordIdValue(command.author_id)
                if command.author_id
                else None,
                content=command.content,
                webhook_discord_id=WebhookDiscordIdValue(command.webhook_id)
                if command.webhook_id
                else None,
                message_type=command.message_type,
                author_is_bot=command.author_is_bot,
                sent_at=command.sent_at,
                edited_at=command.edited_at,
            )
            message.observe(event)

            log_context.unchanged = not await self._save_and_publish(
                command.observation_id,
                message,
            )

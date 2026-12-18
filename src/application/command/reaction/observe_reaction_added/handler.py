import logging
from dataclasses import dataclass
from typing import override

from src.application.command.message.streams import MessageStreamHandler
from src.application.command.reaction.observe_reaction_added.command import (
    ObserveReactionAddedCommand,
)
from src.application.command.reaction.observe_reaction_added.exception import (
    ObservationIdentityConflictException,
)
from src.domain.event.reaction import ReactionAddedDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue
from src.domain.values.user import UserDiscordIdValue

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class ObserveReactionAddedCommandHandler(
    MessageStreamHandler[ObserveReactionAddedCommand],
):
    @override
    async def handle(self, command: ObserveReactionAddedCommand) -> None:
        log_context = self._log_context(
            logger,
            command,
            channel_discord_id=command.channel_id,
            message_discord_id=command.message_id,
        )

        with log_context:
            reactions = await self._open_reactions(
                guild_id=command.guild_id,
                channel_id=command.channel_id,
                message_id=command.message_id,
                conflict=ObservationIdentityConflictException,
            )
            if reactions is None:
                log_context.unchanged = True

                return

            event = ReactionAddedDomainEvent(
                aggregate_id=reactions.id,
                guild_discord_id=GuildDiscordIdValue(command.guild_id),
                channel_discord_id=ChannelDiscordIdValue(command.channel_id),
                observed_at=command.observed_at,
                occurred_at=command.occurred_at,
                message_discord_id=MessageDiscordIdValue(command.message_id),
                reaction=command.reaction,
                message_author_discord_id=UserDiscordIdValue(command.message_author_id)
                if command.message_author_id
                else None,
            )
            reactions.observe(event)

            log_context.unchanged = not await self._save_and_publish(
                command.observation_id,
                reactions,
            )

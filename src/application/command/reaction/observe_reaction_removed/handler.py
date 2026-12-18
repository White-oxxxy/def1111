import logging
from dataclasses import dataclass
from typing import override

from src.application.command.message.streams import MessageStreamHandler
from src.application.command.reaction.observe_reaction_removed.command import (
    ObserveReactionRemovedCommand,
)
from src.application.command.reaction.observe_reaction_removed.exception import (
    ObservationIdentityConflictException,
)
from src.domain.event.reaction import ReactionRemovedDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class ObserveReactionRemovedCommandHandler(
    MessageStreamHandler[ObserveReactionRemovedCommand],
):
    @override
    async def handle(self, command: ObserveReactionRemovedCommand) -> None:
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

            event = ReactionRemovedDomainEvent(
                aggregate_id=reactions.id,
                guild_discord_id=GuildDiscordIdValue(command.guild_id),
                channel_discord_id=ChannelDiscordIdValue(command.channel_id),
                observed_at=command.observed_at,
                occurred_at=command.occurred_at,
                message_discord_id=MessageDiscordIdValue(command.message_id),
                reaction=command.reaction,
            )
            reactions.observe(event)

            log_context.unchanged = not await self._save_and_publish(
                command.observation_id,
                reactions,
            )

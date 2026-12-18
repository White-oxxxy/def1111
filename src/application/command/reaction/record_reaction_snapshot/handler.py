import logging
from dataclasses import dataclass
from typing import override

from src.application.command.message.streams import MessageStreamHandler
from src.application.command.reaction.record_reaction_snapshot.command import (
    RecordReactionSnapshotCommand,
)
from src.application.command.reaction.record_reaction_snapshot.exception import (
    ObservationIdentityConflictException,
)
from src.domain.event.reaction import ReactionStateSnapshotRecordedDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class RecordReactionSnapshotCommandHandler(
    MessageStreamHandler[RecordReactionSnapshotCommand],
):
    @override
    async def handle(self, command: RecordReactionSnapshotCommand) -> None:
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

            event = ReactionStateSnapshotRecordedDomainEvent(
                aggregate_id=reactions.id,
                guild_discord_id=GuildDiscordIdValue(command.guild_id),
                channel_discord_id=ChannelDiscordIdValue(command.channel_id),
                observed_at=command.observed_at,
                occurred_at=command.occurred_at,
                message_discord_id=MessageDiscordIdValue(command.message_id),
                reactions=command.reactions,
            )
            reactions.observe(event)

            log_context.unchanged = not await self._save_and_publish(
                command.observation_id,
                reactions,
            )

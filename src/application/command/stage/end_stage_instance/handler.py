import logging
from dataclasses import dataclass
from typing import override

from src.application.command.stage.end_stage_instance.command import (
    EndStageInstanceCommand,
)
from src.application.command.stage.end_stage_instance.exception import (
    ObservationIdentityConflictException,
)
from src.application.command.stage.observation import StageObservationHandler
from src.domain.event.stage import StageInstanceEndedDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.stage.base import StageInstanceDiscordIdValue

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class EndStageInstanceCommandHandler(
    StageObservationHandler[EndStageInstanceCommand],
):
    @override
    async def handle(self, command: EndStageInstanceCommand) -> None:
        log_context = self._log_context(
            logger,
            command,
            channel_discord_id=command.channel_id,
            stage_instance_discord_id=command.stage_instance_id,
        )

        with log_context:
            stage = await self._load_stage(
                command, ObservationIdentityConflictException
            )
            event = StageInstanceEndedDomainEvent(
                aggregate_id=stage.id,
                guild_discord_id=GuildDiscordIdValue(command.guild_id),
                channel_discord_id=ChannelDiscordIdValue(command.channel_id),
                observed_at=command.observed_at,
                occurred_at=command.occurred_at,
                stage_instance_discord_id=StageInstanceDiscordIdValue(
                    command.stage_instance_id
                ),
            )
            stage.observe(event)

            log_context.unchanged = not await self._save_and_publish(
                command.observation_id,
                stage,
            )

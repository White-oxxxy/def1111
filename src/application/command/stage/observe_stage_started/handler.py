import logging
from dataclasses import dataclass
from typing import override

from src.application.command.stage.observation import StageObservationHandler
from src.application.command.stage.observe_stage_started.command import (
    ObserveStageStartedCommand,
)
from src.application.command.stage.observe_stage_started.exception import (
    ObservationIdentityConflictException,
)
from src.domain.event.stage import StageInstanceStartedDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.stage.base import (
    StageInstanceDiscordIdValue,
    StageInstanceTopicNameValue,
)

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class ObserveStageStartedCommandHandler(
    StageObservationHandler[ObserveStageStartedCommand],
):
    @override
    async def handle(self, command: ObserveStageStartedCommand) -> None:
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
            event = StageInstanceStartedDomainEvent(
                aggregate_id=stage.id,
                guild_discord_id=GuildDiscordIdValue(command.guild_id),
                channel_discord_id=ChannelDiscordIdValue(command.channel_id),
                observed_at=command.observed_at,
                occurred_at=command.occurred_at,
                stage_instance_discord_id=StageInstanceDiscordIdValue(
                    command.stage_instance_id
                ),
                topic=StageInstanceTopicNameValue(command.topic),
            )
            stage.observe(event)

            log_context.unchanged = not await self._save_and_publish(
                command.observation_id,
                stage,
            )

import logging
from dataclasses import dataclass
from typing import override

from src.application.command.observation import ObservationHandler
from src.application.command.voice.interrupt_voice_observation.command import (
    InterruptVoiceObservationCommand,
)
from src.domain.aggregates.voice.base import VoiceAggregate
from src.domain.event_store.base import AggregateType, StreamKey
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.user import UserDiscordIdValue

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class InterruptVoiceObservationCommandHandler(
    ObservationHandler[InterruptVoiceObservationCommand],
):
    @override
    async def handle(self, command: InterruptVoiceObservationCommand) -> None:
        log_context = self._log_context(
            logger,
            command,
            user_discord_id=command.user_id,
        )

        with log_context:
            key = StreamKey(
                aggregate_type=AggregateType.VOICE,
                guild_id=command.guild_id,
                entity_id=command.user_id,
            )
            aggregate_id = await self._event_store.find_stream(key)
            if aggregate_id is None:
                log_context.unchanged = True

                return

            history = await self._event_store.load(aggregate_id)
            if not history:
                log_context.unchanged = True

                return

            voice = VoiceAggregate.rehydrate(history)
            if voice.channel_discord_id is None:
                log_context.unchanged = True

                return

            voice.interrupt(
                guild_discord_id=GuildDiscordIdValue(command.guild_id),
                user_discord_id=UserDiscordIdValue(command.user_id),
                observed_at=command.observed_at,
            )

            log_context.unchanged = not await self._save_and_publish(
                command.observation_id,
                voice,
            )

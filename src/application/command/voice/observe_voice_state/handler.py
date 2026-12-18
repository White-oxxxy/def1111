import logging
from dataclasses import dataclass
from typing import override

from src.application.command.voice.observe_voice_state.command import (
    ObserveVoiceStateCommand,
)
from src.application.command.voice.state import VoiceStateHandler

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class ObserveVoiceStateCommandHandler(
    VoiceStateHandler[ObserveVoiceStateCommand],
):
    @override
    async def handle(self, command: ObserveVoiceStateCommand) -> None:
        log_context = self._log_context(
            logger,
            command,
            user_discord_id=command.user_id,
            channel_discord_id=command.channel_id,
        )

        with log_context:
            log_context.unchanged = not await self._observe_state(
                command,
                snapshot=False,
            )

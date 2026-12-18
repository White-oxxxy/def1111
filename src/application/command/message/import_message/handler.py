import logging
from dataclasses import dataclass
from typing import override

from src.application.command.message.import_message.command import ImportMessageCommand
from src.application.command.message.import_message.exception import (
    ObservationIdentityConflictException,
)
from src.application.command.message.origin import MessageOriginHandler

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class ImportMessageCommandHandler(
    MessageOriginHandler[ImportMessageCommand],
):
    @override
    async def handle(self, command: ImportMessageCommand) -> None:
        log_context = self._log_context(
            logger,
            command,
            channel_discord_id=command.channel_id,
            message_discord_id=command.message_id,
        )

        with log_context:
            log_context.unchanged = not await self._record_origin(
                command,
                conflict=ObservationIdentityConflictException,
            )

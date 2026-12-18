import logging
from dataclasses import dataclass
from typing import override

from src.application.command.message.observe_messages_bulk_deleted.command import (
    ObserveMessagesBulkDeletedCommand,
)
from src.application.command.message.observe_messages_bulk_deleted.exception import (
    ObservationIdentityConflictException,
)
from src.application.command.message.streams import MessageStreamHandler

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class ObserveMessagesBulkDeletedCommandHandler(
    MessageStreamHandler[ObserveMessagesBulkDeletedCommand],
):
    @override
    async def handle(self, command: ObserveMessagesBulkDeletedCommand) -> None:
        log_context = self._log_context(
            logger,
            command,
            channel_discord_id=command.channel_id,
        )

        with log_context:
            log_context.unchanged = not await self._delete_messages(
                command=command,
                channel_id=command.channel_id,
                message_ids=command.message_ids,
                conflict=ObservationIdentityConflictException,
            )

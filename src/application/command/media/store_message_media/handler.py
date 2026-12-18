import logging
from dataclasses import dataclass
from typing import override

from src.application.command.base import BaseCommandHandler
from src.application.command.media.store_message_media.command import (
    StoreMessageMediaCommand,
)
from src.application.command.media.store_message_media.exception import (
    MediaFileConflictException,
)
from src.application.handler_log import HandlerLogContext
from src.application.ports.event_bus import EventBus
from src.application.ports.media_storage.metadata import (
    MediaFileDataMapper,
    MediaReservation,
)

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class StoreMessageMediaCommandHandler(BaseCommandHandler[StoreMessageMediaCommand]):
    _media_files: MediaFileDataMapper
    _event_bus: EventBus

    @override
    async def handle(self, command: StoreMessageMediaCommand) -> None:
        reference = command.upload.reference
        log_context = HandlerLogContext(
            logger=logger,
            handler_name=type(self).__name__,
            operation="command.handle",
            observation_id=command.observation_id,
            guild_discord_id=reference.guild_id,
            message_discord_id=reference.message_id,
            file_id=reference.file_id,
        )

        with log_context:
            state = await self._media_files.reserve(command.upload)
            if state == MediaReservation.CONFLICT:
                raise MediaFileConflictException()

            if state == MediaReservation.READY:
                await self._event_bus.publish_media_stored(command.upload)

            elif state == MediaReservation.UNCHANGED:
                log_context.unchanged = True

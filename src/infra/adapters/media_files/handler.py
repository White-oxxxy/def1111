from dataclasses import dataclass

from src.application.command.media.store_message_media.command import (
    StoreMessageMediaCommand,
)
from src.application.command.media.store_message_media.exception import (
    StoreMessageMediaCommandHandlerException,
)
from src.application.command.media.store_message_media.handler import (
    StoreMessageMediaCommandHandler,
)
from src.application.ports.media_storage.metadata import MediaUpload
from src.application.ports.media_storage.reference import MediaReference
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.media import (
    MediaStagedIntegrationEvent,
)


@dataclass(
    slots=True,
    kw_only=True,
)
class MediaStagedHandler:
    _handler: StoreMessageMediaCommandHandler

    async def handle(self, event: BaseIntegrationEvent) -> None:
        if (
            not isinstance(event, MediaStagedIntegrationEvent)
            or event.source_context != "Collector"
            or event.event_type != "media.staged"
            or event.event_version != 1
            or event.aggregate_type != "MediaCapture"
            or event.aggregate_id != str(event.capture_id)
        ):
            raise InboxMessageRejectedException(event_id=event.event_id)

        try:
            command = StoreMessageMediaCommand(
                observation_id=event.observation_id,
                upload=MediaUpload(
                    capture_id=event.capture_id,
                    reference=MediaReference(
                        guild_id=event.guild_id,
                        message_id=event.message_id,
                        source=event.source,
                        media_id=event.media_id,
                    ),
                    content_type=event.content_type,
                    size_bytes=event.size_bytes,
                    checksum=event.checksum,
                ),
            )
            await self._handler.handle(command)

        except StoreMessageMediaCommandHandlerException as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

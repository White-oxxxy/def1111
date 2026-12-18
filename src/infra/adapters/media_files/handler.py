from dataclasses import dataclass

from src.application.command.media.store_message_media.exception import (
    StoreMessageMediaCommandHandlerException,
)
from src.application.command.media.store_message_media.handler import (
    StoreMessageMediaCommandHandler,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.media_files.convertor import MediaStagedConvertor
from src.infra.adapters.media_files.validator import MediaStagedValidator
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)


@dataclass(
    slots=True,
    kw_only=True,
)
class MediaStagedHandler:
    _handler: StoreMessageMediaCommandHandler
    _validator: MediaStagedValidator
    _convertor: MediaStagedConvertor

    async def handle(self, event: BaseIntegrationEvent) -> None:
        staged = self._validator.validate(event)
        try:
            command = self._convertor.to_command(staged)
            await self._handler.handle(command)

        except StoreMessageMediaCommandHandlerException as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

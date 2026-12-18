from dataclasses import dataclass
from typing import override

from src.application.ports.readers.media_gallery.projection_writer import (
    MediaGalleryProjectionWriter,
)
from src.application.ports.readers.message_feed.projection_writer import (
    MessageProjectionWriter,
)
from src.application.projection.base import ProjectionHandler
from src.application.projection.message.convertor import MessageReadModelConvertor
from src.application.projection.message.gallery import MessageGalleryConvertor
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.base import DomainEvent
from src.domain.event.message import (
    MessageDomainEvent,
    MessageEditedDomainEvent,
    MessageOriginRecordedDomainEvent,
)


@dataclass(
    slots=True,
    kw_only=True,
)
class MessageProjectionHandler(ProjectionHandler):
    event_type = MessageDomainEvent
    _messages: MessageProjectionWriter
    _gallery: MediaGalleryProjectionWriter

    @override
    async def _write(self, events: list[DomainEvent], *, last_version: int) -> None:
        aggregate = MessageAggregate.rehydrate(events)
        edited_at = None

        for event in events:
            if isinstance(event, MessageEditedDomainEvent):
                timestamp = event.effective_at
            elif (
                isinstance(event, MessageOriginRecordedDomainEvent) and event.edited_at
            ):
                timestamp = event.edited_at
            else:
                continue

            if aggregate.deleted_at is not None and timestamp > aggregate.deleted_at:
                continue

            if edited_at is None or timestamp > edited_at:
                edited_at = timestamp

        message = MessageReadModelConvertor.from_aggregate(
            aggregate,
            edited_at=edited_at,
        )

        await self._messages.save(message)
        await self._gallery.save(
            MessageGalleryConvertor.from_message(message),
            version=message.aggregate_version,
        )

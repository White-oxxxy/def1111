import logging
from dataclasses import dataclass
from typing import override

from src.application.ports.event_bus import EventBus
from src.application.ports.media_storage.metadata import MediaUpload
from src.domain.event.base import DomainEvent
from src.infra.adapters.inbox_outbox.exception.outbox import OutboxException
from src.infra.adapters.inbox_outbox.ports.outbox import Outbox
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.events import event_log_context
from src.infra.adapters.message_broker.integration_events.media import (
    MediaStoredIntegrationEvent,
)

logger = logging.getLogger(__name__)


@dataclass
class EventBusAdapter(EventBus):
    _outbox: Outbox

    @override
    async def publish(self, event: DomainEvent) -> None:
        await self._publish(event)

    @override
    async def publish_media_stored(self, upload: MediaUpload) -> None:
        reference = upload.reference
        await self._publish(
            MediaStoredIntegrationEvent(
                aggregate_id=str(upload.capture_id),
                capture_id=upload.capture_id,
                guild_id=reference.guild_id,
                message_id=reference.message_id,
                media_id=reference.media_id,
                source=reference.source,
                size_bytes=upload.size_bytes,
                checksum=upload.checksum,
            )
        )

    async def _publish(self, event: DomainEvent | MediaStoredIntegrationEvent) -> None:
        with event_log_context(event, operation="event_bus.publish"):
            try:
                await self._outbox.add(event=event)

            except OutboxException as err:
                logger.exception(
                    msg="Event bus: Failed to send event to outbox",
                    extra={
                        "event_name": event.__class__.__name__,
                        "error_type": type(err).__name__,
                        "log_type": LogType.DEV,
                    },
                )

                raise

            else:
                logger.debug(
                    msg="Event sent to outbox",
                    extra={
                        "event_name": event.__class__.__name__,
                        "log_type": LogType.DEV,
                    },
                )

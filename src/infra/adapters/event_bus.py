import logging
from dataclasses import dataclass

from src.application.ports.event_bus import EventBus
from src.domain.event.base import DomainEvent
from src.infra.adapters.inbox_outbox.exception.outbox import OutboxException
from src.infra.adapters.inbox_outbox.ports.outbox import Outbox
from src.infra.adapters.log.constants import LogType

logger = logging.getLogger(__name__)


@dataclass
class EventBusAdapter(EventBus):
    _outbox: Outbox

    async def publish(self, event: DomainEvent) -> None:
        try:
            await self._outbox.add(event=event)

        except OutboxException as err:
            logger.exception(
                msg="Event bus: Failed to send event to outbox",
                extra={
                    "event_name": event.__class__.__name__,
                    "error": str(err),
                    "log_type": LogType.DEV,
                },
            )

            raise

        else:
            logger.debug(
                msg="Event sent to outbox",
                extra={
                    "event_name": event.__class__.__name__,
                    "log_type": LogType.DEV
                },
            )

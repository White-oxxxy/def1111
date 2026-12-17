import logging
from collections.abc import Callable
from dataclasses import dataclass

from src.application.ports.transactional_manager import TransactionalManager
from src.infra.adapters.inbox_outbox.message import MessageStatus
from src.infra.adapters.inbox_outbox.ports.outbox import Outbox
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.events import event_log_context
from src.infra.adapters.message_broker.exception import (
    EventSerializationException,
    SchemaCompatibilityException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.port import MessageBroker

logger = logging.getLogger(__name__)


@dataclass
class OutboxProcessor:
    _outbox: Outbox
    _broker: MessageBroker
    _transactional_manager: TransactionalManager
    _route: Callable[[BaseIntegrationEvent], tuple[str, str | None]]

    async def process_next(self) -> MessageStatus | None:
        async with self._transactional_manager.transaction():
            event = await self._outbox.get_next_pending()

            if event is None:
                return None

            topic, key = self._route(event)

            with event_log_context(event, topic=topic):
                try:
                    await self._broker.publish_message(
                        key=key,
                        queue_name=topic,
                        p_message=Message(body=event),
                    )

                except (
                    EventSerializationException,
                    SchemaCompatibilityException,
                ) as err:
                    logger.error(
                        msg="Outbox processor: event rejected",
                        extra={
                            "event_id": event.event_id,
                            "topic": topic,
                            "error_type": type(err).__name__,
                            "log_type": LogType.DEV,
                        },
                    )

                    await self._outbox.mark_as_failed(event_id=event.event_id)

                    return MessageStatus.FAILED

                await self._outbox.mark_as_published(event_id=event.event_id)

        return MessageStatus.PUBLISHED

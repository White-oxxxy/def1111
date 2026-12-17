import logging
from collections.abc import (
    Awaitable,
    Callable,
)
from dataclasses import dataclass

from src.application.ports.transactional_manager import TransactionalManager
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.inbox_outbox.message import MessageStatus
from src.infra.adapters.inbox_outbox.ports.inbox import Inbox
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.events import event_log_context
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)

logger = logging.getLogger(__name__)


@dataclass
class InboxProcessor:
    _inbox: Inbox
    _transactional_manager: TransactionalManager
    _handle: Callable[[BaseIntegrationEvent], Awaitable[None]]

    async def process_next(self) -> MessageStatus | None:
        async with self._transactional_manager.transaction():
            event = await self._inbox.get_next_pending()

            if event is None:
                return None

            with event_log_context(event):
                try:
                    async with self._transactional_manager.transaction(nested=True):
                        await self._handle(event)

                except InboxMessageRejectedException as err:
                    if err.event_id != event.event_id:
                        raise

                    logger.warning(
                        msg="Inbox processor: event rejected by handler",
                        extra={
                            "event_id": event.event_id,
                            "event_name": event.event_type,
                            "log_type": LogType.DEV,
                        },
                    )

                    await self._inbox.mark_as_failed(event_id=event.event_id)

                    return MessageStatus.FAILED

                await self._inbox.mark_as_processed(event_id=event.event_id)

        return MessageStatus.PROCESSED

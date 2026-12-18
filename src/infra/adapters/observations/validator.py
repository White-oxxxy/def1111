from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.observation import (
    MessageDeletionObservedIntegrationEvent,
    MessageObservation,
    MessageObservedIntegrationEvent,
    MessagesBulkDeletionObservedIntegrationEvent,
    MessageUpdateObservedIntegrationEvent,
)
from src.infra.adapters.observations.base import ObservationValidator


class MessageObservationValidator:
    @staticmethod
    def validate(event: BaseIntegrationEvent) -> None:
        if not isinstance(event, MessageObservation):
            raise InboxMessageRejectedException(event_id=event.event_id)
        ObservationValidator.validate_metadata(event)

        match event:
            case MessageObservedIntegrationEvent(event_type="message.observed"):
                if (
                    event.source not in ("gateway", "history")
                    or (event.webhook_id is not None and event.author_id is not None)
                    or (event.author_is_bot is not None and event.author_id is None)
                ):
                    raise InboxMessageRejectedException(event_id=event.event_id)
            case MessageUpdateObservedIntegrationEvent(event_type="message.updated"):
                if event.edited_at is None and event.content is None:
                    raise InboxMessageRejectedException(event_id=event.event_id)
            case MessageDeletionObservedIntegrationEvent(event_type="message.deleted"):
                return
            case MessagesBulkDeletionObservedIntegrationEvent(
                event_type="messages.bulk_deleted"
            ):
                return
            case _:
                raise InboxMessageRejectedException(event_id=event.event_id)

        if event.content is not None and event.content.media is not None:
            for item in event.content.media:
                if not item.media_id.strip() or (item.kind == "sticker") != (
                    item.source == "sticker"
                ):
                    raise InboxMessageRejectedException(event_id=event.event_id)

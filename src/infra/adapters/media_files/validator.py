from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.media import (
    MediaStagedIntegrationEvent,
)


class MediaStagedValidator:
    @staticmethod
    def validate(event: BaseIntegrationEvent) -> MediaStagedIntegrationEvent:
        if (
            not isinstance(event, MediaStagedIntegrationEvent)
            or event.source_context != "Collector"
            or event.event_type != "media.staged"
            or event.event_version != 1
            or event.aggregate_type != "MediaCapture"
            or event.aggregate_id != str(event.capture_id)
        ):
            raise InboxMessageRejectedException(event_id=event.event_id)

        return event

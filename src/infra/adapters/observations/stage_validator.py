from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.stage_observation import (
    StageDeletionObservedIntegrationEvent,
    StageInstanceObservedIntegrationEvent,
    StageObservation,
    StageUpdateObservedIntegrationEvent,
)
from src.infra.adapters.observations.base import ObservationValidator


class StageObservationValidator:
    @staticmethod
    def validate(event: BaseIntegrationEvent) -> None:
        if not isinstance(event, StageObservation):
            raise InboxMessageRejectedException(event_id=event.event_id)
        ObservationValidator.validate_metadata(event)

        match event:
            case (
                StageInstanceObservedIntegrationEvent(
                    event_type="stage.instance_observed",
                    source="gateway" | "reconciliation",
                )
                | StageUpdateObservedIntegrationEvent(
                    event_type="stage.updated", source="gateway"
                )
            ):
                if 1 <= len(event.topic) <= 120:
                    return
            case StageDeletionObservedIntegrationEvent(
                event_type="stage.deleted", source="gateway"
            ):
                return

        raise InboxMessageRejectedException(event_id=event.event_id)

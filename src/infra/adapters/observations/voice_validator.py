from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.voice_observation import (
    VoiceObservation,
    VoiceObservationInterruptedIntegrationEvent,
    VoiceStateObservedIntegrationEvent,
)
from src.infra.adapters.observations.base import ObservationValidator


class VoiceObservationValidator:
    @staticmethod
    def validate(event: BaseIntegrationEvent) -> None:
        if not isinstance(event, VoiceObservation):
            raise InboxMessageRejectedException(event_id=event.event_id)
        ObservationValidator.validate_metadata(event)

        match event:
            case VoiceStateObservedIntegrationEvent(
                event_type="voice.state_observed", source="gateway" | "reconciliation"
            ):
                has_channel = event.channel_id is not None
                has_flags = event.flags is not None
                if event.connected == has_channel == has_flags:
                    return
            case VoiceObservationInterruptedIntegrationEvent(
                event_type="voice.observation_interrupted", source="gateway"
            ):
                return

        raise InboxMessageRejectedException(event_id=event.event_id)

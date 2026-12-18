from dataclasses import dataclass

from src.application.command.voice.exception import CommandHandlerVoiceException
from src.application.command.voice.interrupt_voice_observation.command import (
    InterruptVoiceObservationCommand,
)
from src.application.command.voice.observe_voice_state.command import (
    ObserveVoiceStateCommand,
)
from src.application.command.voice.reconcile_voice_state.command import (
    ReconcileVoiceStateCommand,
)
from src.domain.values.exception import ValueObjectException
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.voice_observation import (
    VoiceObservationInterruptedIntegrationEvent,
    VoiceStateObservedIntegrationEvent,
)
from src.infra.adapters.observations.voice_convertor import VoiceObservationConvertor
from src.infra.adapters.observations.voice_validator import VoiceObservationValidator

type VoiceCommand = (
    ObserveVoiceStateCommand
    | ReconcileVoiceStateCommand
    | InterruptVoiceObservationCommand
)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class VoiceCommandFactory:
    _validator: VoiceObservationValidator
    _convertor: VoiceObservationConvertor

    def to_command(self, event: BaseIntegrationEvent) -> VoiceCommand:
        self._validator.validate(event)
        try:
            match event:
                case VoiceStateObservedIntegrationEvent(source="gateway"):
                    return self._convertor.from_gateway(event)
                case VoiceStateObservedIntegrationEvent(source="reconciliation"):
                    return self._convertor.from_snapshot(event)
                case VoiceObservationInterruptedIntegrationEvent():
                    return self._convertor.from_interruption(event)
                case _:
                    raise InboxMessageRejectedException(event_id=event.event_id)
        except (CommandHandlerVoiceException, ValueObjectException) as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

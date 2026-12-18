from adaptix import P
from adaptix.conversion import allow_unlinked_optional, impl_converter, link_constant

from src.application.command.voice.interrupt_voice_observation.command import (
    InterruptVoiceObservationCommand,
)
from src.application.command.voice.observe_voice_state.command import (
    ObserveVoiceStateCommand,
)
from src.application.command.voice.reconcile_voice_state.command import (
    ReconcileVoiceStateCommand,
)
from src.infra.adapters.message_broker.integration_events.voice_observation import (
    VoiceObservationInterruptedIntegrationEvent,
    VoiceStateObservedIntegrationEvent,
)


class VoiceObservationConvertor:
    @staticmethod
    @impl_converter(
        recipe=[
            link_constant(P.source, value="gateway"),
            allow_unlinked_optional(P.occurred_at),
        ]
    )
    def from_gateway(
        event: VoiceStateObservedIntegrationEvent,
    ) -> ObserveVoiceStateCommand: ...

    @staticmethod
    @impl_converter(
        recipe=[
            link_constant(P.source, value="reconciliation"),
            allow_unlinked_optional(P.occurred_at),
        ]
    )
    def from_snapshot(
        event: VoiceStateObservedIntegrationEvent,
    ) -> ReconcileVoiceStateCommand: ...

    @staticmethod
    @impl_converter(recipe=[allow_unlinked_optional(P.occurred_at)])
    def from_interruption(
        event: VoiceObservationInterruptedIntegrationEvent,
    ) -> InterruptVoiceObservationCommand: ...

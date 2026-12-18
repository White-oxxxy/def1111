from dataclasses import dataclass

from src.application.command.voice.exception import CommandHandlerVoiceException
from src.application.command.voice.interrupt_voice_observation.command import (
    InterruptVoiceObservationCommand,
)
from src.application.command.voice.interrupt_voice_observation.handler import (
    InterruptVoiceObservationCommandHandler,
)
from src.application.command.voice.observe_voice_state.command import (
    ObserveVoiceStateCommand,
)
from src.application.command.voice.observe_voice_state.handler import (
    ObserveVoiceStateCommandHandler,
)
from src.application.command.voice.reconcile_voice_state.command import (
    ReconcileVoiceStateCommand,
)
from src.application.command.voice.reconcile_voice_state.handler import (
    ReconcileVoiceStateCommandHandler,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.observations.voice_factory import VoiceCommandFactory


@dataclass(
    slots=True,
    kw_only=True,
)
class VoiceObservedHandler:
    _factory: VoiceCommandFactory
    _gateway: ObserveVoiceStateCommandHandler
    _snapshot: ReconcileVoiceStateCommandHandler
    _interruption: InterruptVoiceObservationCommandHandler

    async def handle(self, event: BaseIntegrationEvent) -> None:
        command = self._factory.to_command(event)
        try:
            match command:
                case ObserveVoiceStateCommand():
                    await self._gateway.handle(command)
                case ReconcileVoiceStateCommand():
                    await self._snapshot.handle(command)
                case InterruptVoiceObservationCommand():
                    await self._interruption.handle(command)
        except CommandHandlerVoiceException as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

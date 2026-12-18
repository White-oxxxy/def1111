from dataclasses import dataclass

from src.application.command.stage.change_stage_topic.command import (
    ChangeStageTopicCommand,
)
from src.application.command.stage.discover_stage_instance.command import (
    DiscoverStageInstanceCommand,
)
from src.application.command.stage.end_stage_instance.command import (
    EndStageInstanceCommand,
)
from src.application.command.stage.exception import CommandHandlerStageException
from src.application.command.stage.observe_stage_started.command import (
    ObserveStageStartedCommand,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.stage_observation import (
    StageDeletionObservedIntegrationEvent,
    StageInstanceObservedIntegrationEvent,
    StageUpdateObservedIntegrationEvent,
)
from src.infra.adapters.observations.stage_convertor import StageObservationConvertor
from src.infra.adapters.observations.stage_validator import StageObservationValidator

type StageCommand = (
    ObserveStageStartedCommand
    | DiscoverStageInstanceCommand
    | ChangeStageTopicCommand
    | EndStageInstanceCommand
)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class StageCommandFactory:
    _validator: StageObservationValidator
    _convertor: StageObservationConvertor

    def to_command(self, event: BaseIntegrationEvent) -> StageCommand:
        self._validator.validate(event)
        try:
            match event:
                case StageInstanceObservedIntegrationEvent(source="gateway"):
                    return self._convertor.from_create(event)
                case StageInstanceObservedIntegrationEvent(source="reconciliation"):
                    return self._convertor.from_snapshot(event)
                case StageUpdateObservedIntegrationEvent():
                    return self._convertor.from_update(event)
                case StageDeletionObservedIntegrationEvent():
                    return self._convertor.from_delete(event)
                case _:
                    raise InboxMessageRejectedException(event_id=event.event_id)
        except CommandHandlerStageException as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

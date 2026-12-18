from dataclasses import dataclass

from src.application.command.stage.change_stage_topic.command import (
    ChangeStageTopicCommand,
)
from src.application.command.stage.change_stage_topic.handler import (
    ChangeStageTopicCommandHandler,
)
from src.application.command.stage.discover_stage_instance.command import (
    DiscoverStageInstanceCommand,
)
from src.application.command.stage.discover_stage_instance.handler import (
    DiscoverStageInstanceCommandHandler,
)
from src.application.command.stage.end_stage_instance.command import (
    EndStageInstanceCommand,
)
from src.application.command.stage.end_stage_instance.handler import (
    EndStageInstanceCommandHandler,
)
from src.application.command.stage.exception import CommandHandlerStageException
from src.application.command.stage.observe_stage_started.command import (
    ObserveStageStartedCommand,
)
from src.application.command.stage.observe_stage_started.handler import (
    ObserveStageStartedCommandHandler,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.observations.stage_factory import StageCommandFactory


@dataclass(
    slots=True,
    kw_only=True,
)
class StageObservedHandler:
    _factory: StageCommandFactory
    _create: ObserveStageStartedCommandHandler
    _snapshot: DiscoverStageInstanceCommandHandler
    _update: ChangeStageTopicCommandHandler
    _delete: EndStageInstanceCommandHandler

    async def handle(self, event: BaseIntegrationEvent) -> None:
        command = self._factory.to_command(event)
        try:
            match command:
                case ObserveStageStartedCommand():
                    await self._create.handle(command)
                case DiscoverStageInstanceCommand():
                    await self._snapshot.handle(command)
                case ChangeStageTopicCommand():
                    await self._update.handle(command)
                case EndStageInstanceCommand():
                    await self._delete.handle(command)
        except CommandHandlerStageException as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

from adaptix import P
from adaptix.conversion import allow_unlinked_optional, impl_converter, link_constant

from src.application.command.stage.change_stage_topic.command import (
    ChangeStageTopicCommand,
)
from src.application.command.stage.discover_stage_instance.command import (
    DiscoverStageInstanceCommand,
)
from src.application.command.stage.end_stage_instance.command import (
    EndStageInstanceCommand,
)
from src.application.command.stage.observe_stage_started.command import (
    ObserveStageStartedCommand,
)
from src.infra.adapters.message_broker.integration_events.stage_observation import (
    StageDeletionObservedIntegrationEvent,
    StageInstanceObservedIntegrationEvent,
    StageUpdateObservedIntegrationEvent,
)


class StageObservationConvertor:
    @staticmethod
    @impl_converter(
        recipe=[
            link_constant(P.source, value="gateway"),
            allow_unlinked_optional(P.occurred_at),
        ]
    )
    def from_create(
        event: StageInstanceObservedIntegrationEvent,
    ) -> ObserveStageStartedCommand: ...

    @staticmethod
    @impl_converter(
        recipe=[
            link_constant(P.source, value="reconciliation"),
            allow_unlinked_optional(P.occurred_at),
        ]
    )
    def from_snapshot(
        event: StageInstanceObservedIntegrationEvent,
    ) -> DiscoverStageInstanceCommand: ...

    @staticmethod
    @impl_converter(recipe=[allow_unlinked_optional(P.occurred_at)])
    def from_update(
        event: StageUpdateObservedIntegrationEvent,
    ) -> ChangeStageTopicCommand: ...

    @staticmethod
    @impl_converter(recipe=[allow_unlinked_optional(P.occurred_at)])
    def from_delete(
        event: StageDeletionObservedIntegrationEvent,
    ) -> EndStageInstanceCommand: ...

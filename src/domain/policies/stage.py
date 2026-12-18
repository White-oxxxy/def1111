from typing import TYPE_CHECKING

from src.domain.aggregates.stage.exception import UnsupportedStageInstanceEventException
from src.domain.event.stage import (
    StageInstanceDiscoveredDomainEvent,
    StageInstanceDomainEvent,
    StageInstanceEndedDomainEvent,
    StageInstanceStartedDomainEvent,
    StageTopicChangedDomainEvent,
)

if TYPE_CHECKING:
    from src.domain.aggregates.stage.base import StageInstanceAggregate


class StageObservationPolicy:
    @staticmethod
    def accepts(stage: StageInstanceAggregate, event: StageInstanceDomainEvent) -> bool:
        match event:
            case StageInstanceDiscoveredDomainEvent():
                return (
                    stage.discovered_at is None
                    and stage.started_at is None
                    and stage.ended_at is None
                )
            case StageInstanceStartedDomainEvent():
                if stage.started_at is not None:
                    return False
                return stage.ended_at is None or (
                    event.occurred_at is not None
                    and event.occurred_at <= stage.ended_at
                )
            case StageTopicChangedDomainEvent():
                return stage.ended_at is None and stage.topic != event.topic
            case StageInstanceEndedDomainEvent():
                return stage.ended_at is None
            case _:
                raise UnsupportedStageInstanceEventException(event=event)

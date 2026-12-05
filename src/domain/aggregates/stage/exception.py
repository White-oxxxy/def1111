from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.aggregates.exception import AggregateException
from src.domain.event.stage import StageInstanceDomainEvent


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class StageInstanceAggregateException(
    AggregateException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Stage instance aggregate exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class EventTypeIsntBelongToStageInstanceException(StageInstanceAggregateException):
    @property
    def message(self) -> str:
        message = "Expected a stage instance's event"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class UnsupportedStageInstanceEventException(StageInstanceAggregateException):
    event: StageInstanceDomainEvent
    
    @property
    def message(self) -> str:
        message = f"Unsupported stage instance event: {type(self.event).__name__}"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class StageBelongsToDifferentDiscordInstanceException(StageInstanceAggregateException):
    @property
    def message(self) -> str:
        message = "Stage event belongs to a different Discord instance"

        return message
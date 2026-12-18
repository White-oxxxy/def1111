from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.aggregates.exception import AggregateException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ActivityAggregateException(
    AggregateException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Activity aggregate exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ActivitysEventsBelongToDifferentStreamsException(ActivityAggregateException):
    @property
    def message(self) -> str:
        message = "Activity event belongs to a different stream"

        return message

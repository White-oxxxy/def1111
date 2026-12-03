from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.aggregates.exception import AggregateException
from src.domain.event.reaction import ReactionDomainEvent


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ReactionAggregateException(
    AggregateException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Reaction aggregate exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class EventTypeIsntBelongToReactionException(ReactionAggregateException):
    @property
    def message(self) -> str:
        message = "Expected a reaction's event"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class UnsupportedReactionEventException(ReactionAggregateException):
    event: ReactionDomainEvent
    
    @property
    def message(self) -> str:
        message = f"Unsupported reaction event: {type(self.event).__name__}"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ReactionsBelongsToDifferentMessageException(ReactionAggregateException):
    @property
    def message(self) -> str:
        message = "Reaction event belongs to a different Discord message"

        return message
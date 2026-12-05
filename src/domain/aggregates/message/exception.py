from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.aggregates.exception import AggregateException
from src.domain.event.message import MessageDomainEvent


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MessageAggregateException(
    AggregateException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Message aggregate exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class DifferentMessagesChannelIdException(MessageAggregateException):
    @property
    def message(self) -> str:
        message = "Message channel cannot change"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class EventTypeIsntBelongToMessageException(MessageAggregateException):
    @property
    def message(self) -> str:
        message = "Expected a message's event"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class UnsupportedMessageEventException(MessageAggregateException):
    event: MessageDomainEvent
    
    @property
    def message(self) -> str:
        message = f"Unsupported message event: {type(self.event).__name__}"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class DifferentMessagesEventsException(MessageAggregateException):
    @property
    def message(self) -> str:
        message = "Message Discord ID cannot change"

        return message


@dataclass(
    frozen=True, 
    slots=True, 
    eq=False,
)
class DifferentMessagesGuildIdException(MessageAggregateException):
    @property
    def message(self) -> str:
        message = "Message guild cannot change"

        return message
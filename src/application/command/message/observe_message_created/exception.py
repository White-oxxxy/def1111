from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.message.exception import CommandHandlerMessageException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObserveMessageCreatedCommandHandlerException(
    CommandHandlerMessageException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Observe message created command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(ObserveMessageCreatedCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(
    ObserveMessageCreatedCommandHandlerException
):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

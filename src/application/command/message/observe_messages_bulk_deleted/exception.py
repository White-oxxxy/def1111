from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.message.exception import CommandHandlerMessageException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObserveMessagesBulkDeletedCommandHandlerException(
    CommandHandlerMessageException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Observe messages bulk deleted command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(ObserveMessagesBulkDeletedCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(
    ObserveMessagesBulkDeletedCommandHandlerException
):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

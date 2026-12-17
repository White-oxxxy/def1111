from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.message.exception import CommandHandlerMessageException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ImportMessageCommandHandlerException(
    CommandHandlerMessageException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Import message command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(ImportMessageCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(ImportMessageCommandHandlerException):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

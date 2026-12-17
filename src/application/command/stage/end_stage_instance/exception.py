from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.stage.exception import CommandHandlerStageException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class EndStageInstanceCommandHandlerException(
    CommandHandlerStageException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "End stage instance command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(EndStageInstanceCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(EndStageInstanceCommandHandlerException):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

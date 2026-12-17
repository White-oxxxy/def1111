from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.stage.exception import CommandHandlerStageException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObserveStageStartedCommandHandlerException(
    CommandHandlerStageException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Observe stage started command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(ObserveStageStartedCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(ObserveStageStartedCommandHandlerException):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

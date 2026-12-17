from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.stage.exception import CommandHandlerStageException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class DiscoverStageInstanceCommandHandlerException(
    CommandHandlerStageException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Discover stage instance command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(DiscoverStageInstanceCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(
    DiscoverStageInstanceCommandHandlerException
):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.reaction.exception import CommandHandlerReactionException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObserveReactionAddedCommandHandlerException(
    CommandHandlerReactionException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Observe reaction added command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(ObserveReactionAddedCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(ObserveReactionAddedCommandHandlerException):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.reaction.exception import CommandHandlerReactionException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObserveReactionRemovedCommandHandlerException(
    CommandHandlerReactionException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Observe reaction removed command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(ObserveReactionRemovedCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(
    ObserveReactionRemovedCommandHandlerException
):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

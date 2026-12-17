from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.reaction.exception import CommandHandlerReactionException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ClearMessageReactionsCommandHandlerException(
    CommandHandlerReactionException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Clear message reactions command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(ClearMessageReactionsCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(
    ClearMessageReactionsCommandHandlerException
):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

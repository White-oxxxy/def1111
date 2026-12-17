from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.reaction.exception import CommandHandlerReactionException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class RecordReactionSnapshotCommandHandlerException(
    CommandHandlerReactionException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Record reaction snapshot command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(RecordReactionSnapshotCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObservationIdentityConflictException(
    RecordReactionSnapshotCommandHandlerException
):
    @property
    def message(self) -> str:
        return "Observation conflicts with the recorded channel"

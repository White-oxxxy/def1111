from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.voice.exception import CommandHandlerVoiceException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ObserveVoiceStateCommandHandlerException(
    CommandHandlerVoiceException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Observe voice state command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(ObserveVoiceStateCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"

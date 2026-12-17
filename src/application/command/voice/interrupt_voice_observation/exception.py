from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.voice.exception import CommandHandlerVoiceException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InterruptVoiceObservationCommandHandlerException(
    CommandHandlerVoiceException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Interrupt voice observation command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidObservationException(InterruptVoiceObservationCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid observation"

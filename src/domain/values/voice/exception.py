from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.values.exception import ValueObjectException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class VoiceValueObjectException(
    ValueObjectException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Voice value object exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidVoiceFlagsException(VoiceValueObjectException):
    @property
    def message(self) -> str:
        return "Voice flags must be booleans"

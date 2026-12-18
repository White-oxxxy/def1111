from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.values.exception import ValueObjectException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class VoiceValueObjectExcption(
    ValueObjectException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Voice value object exception!"

        return message

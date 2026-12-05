from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.values.exception import ValueObjectException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class StageInstanceValueException(
    ValueObjectException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Stage instance value object exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class StageInstanceDiscordIdIncorrectFormatException(StageInstanceValueException):
    @property
    def message(self) -> str:
        message = "Stage instance Discord ID must be a positive decimal string"
        
        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class StageInstanceTopicCannotBeBlankStringException(StageInstanceValueException):
    @property
    def message(self) -> str:
        message = "Stage instance topic must be a non-blank string"

        return message
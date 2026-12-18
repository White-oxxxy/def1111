from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.values.exception import ValueObjectException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ReactionValueException(
    ValueObjectException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Reaction value object exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class UnexpectedEmojiTypeException(ReactionValueException):
    @property
    def message(self) -> str:
        message = "Expected a custom emoji ID or a Unicode emoji"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidReactionKeyException(ReactionValueException):
    @property
    def message(self) -> str:
        return "Invalid reaction key"

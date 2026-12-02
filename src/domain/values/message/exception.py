from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.values.exception import ValueObjectException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MessageValueException(
    ValueObjectException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Message value object exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaTypeNotExistException(MessageValueException):
    media_type: str
    
    @property
    def message(self) -> str:
        message = f"Media type: {self.media_type} does not exist"

        return message
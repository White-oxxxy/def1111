from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.command.media.exception import CommandHandlerMediaException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class StoreMessageMediaCommandHandlerException(
    CommandHandlerMediaException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        return "Store message media command handler exception!"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidMediaException(StoreMessageMediaCommandHandlerException):
    @property
    def message(self) -> str:
        return "Invalid message media"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaNotAttachedException(StoreMessageMediaCommandHandlerException):
    @property
    def message(self) -> str:
        return "Media does not belong to an active message"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaFileConflictException(StoreMessageMediaCommandHandlerException):
    @property
    def message(self) -> str:
        return "Media file is deleted or has different metadata"

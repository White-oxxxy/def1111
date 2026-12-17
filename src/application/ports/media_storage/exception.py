from dataclasses import dataclass

from src.application.exception import ApplicationException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaStorageException(ApplicationException):
    @property
    def message(self) -> str:
        return "Media storage operation failed"

    def __str__(self) -> str:
        return self.message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaNotFoundException(MediaStorageException):
    @property
    def message(self) -> str:
        return "Media file not found"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaAlreadyExistsException(MediaStorageException):
    @property
    def message(self) -> str:
        return "Media object already exists"

from dataclasses import dataclass

from src.application.exception import ApplicationException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaSourceException(ApplicationException):
    @property
    def message(self) -> str:
        return "Media source operation failed"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaSourceConflictException(MediaSourceException):
    @property
    def message(self) -> str:
        return "Source file does not match the capture"

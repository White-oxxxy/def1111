from dataclasses import dataclass

from src.application.exception import ApplicationException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MessageFeedException(ApplicationException):
    @property
    def message(self) -> str:
        return "Message feed operation failed"

    def __str__(self) -> str:
        return self.message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidMessageProjectionException(MessageFeedException):
    @property
    def message(self) -> str:
        return "Invalid message projection"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidMessageFeedQueryException(MessageFeedException):
    @property
    def message(self) -> str:
        return "Invalid message feed query"

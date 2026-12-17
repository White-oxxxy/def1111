from dataclasses import dataclass

from src.application.exception import ApplicationException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ProjectionException(ApplicationException):
    @property
    def message(self) -> str:
        return "Cannot build analytics projection"

    def __str__(self) -> str:
        return self.message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class IncompleteStreamException(ProjectionException):
    @property
    def message(self) -> str:
        return "Projection requires a complete event stream"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidProjectionNotificationException(ProjectionException):
    @property
    def message(self) -> str:
        return "Notification does not match the stored event"

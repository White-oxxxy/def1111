from dataclasses import dataclass

from src.infra.exception import InfraException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ProjectionException(InfraException):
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

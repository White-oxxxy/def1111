from dataclasses import dataclass

from src.application.projection.exception import ProjectionException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ReactionProjectionException(ProjectionException):
    @property
    def message(self) -> str:
        return "Cannot build reaction projection"

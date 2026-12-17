from dataclasses import dataclass
from typing import Literal

from src.application.command.stage.end_stage_instance.exception import (
    InvalidObservationException,
)
from src.application.command.stage.observation import StageObservationCommand


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class EndStageInstanceCommand(StageObservationCommand):
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_stage(InvalidObservationException)

        if self.source != "gateway":
            raise InvalidObservationException()

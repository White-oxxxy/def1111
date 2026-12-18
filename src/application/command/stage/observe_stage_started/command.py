from dataclasses import dataclass
from typing import Literal

from src.application.command.stage.observation import StageObservationCommand
from src.application.command.stage.observe_stage_started.exception import (
    InvalidObservationException,
)
from src.domain.validators.values import non_blank


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObserveStageStartedCommand(StageObservationCommand):
    topic: str
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_stage(InvalidObservationException)

        if self.source != "gateway" or not non_blank(self.topic):
            raise InvalidObservationException()

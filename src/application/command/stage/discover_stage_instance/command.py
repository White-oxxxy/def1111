from dataclasses import dataclass
from typing import Literal

from src.application.command.stage.discover_stage_instance.exception import (
    InvalidObservationException,
)
from src.application.command.stage.observation import StageObservationCommand
from src.domain.validators.values import non_blank


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class DiscoverStageInstanceCommand(StageObservationCommand):
    topic: str
    source: Literal["reconciliation"] = "reconciliation"

    def __post_init__(self) -> None:
        self._validate_stage(InvalidObservationException)

        if self.source != "reconciliation" or not non_blank(self.topic):
            raise InvalidObservationException()

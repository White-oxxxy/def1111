from dataclasses import dataclass
from typing import Literal

from src.application.command.stage.discover_stage_instance.exception import (
    InvalidObservationException,
)
from src.application.command.stage.observation import StageObservationCommand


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

        if (
            self.source != "reconciliation"
            or not isinstance(self.topic, str)
            or not self.topic.strip()
        ):
            raise InvalidObservationException()

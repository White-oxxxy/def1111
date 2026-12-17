from dataclasses import dataclass
from typing import Literal

from src.application.command.stage.change_stage_topic.exception import (
    InvalidObservationException,
)
from src.application.command.stage.observation import StageObservationCommand


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ChangeStageTopicCommand(StageObservationCommand):
    topic: str
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_stage(InvalidObservationException)

        if (
            self.source != "gateway"
            or not isinstance(self.topic, str)
            or not self.topic.strip()
        ):
            raise InvalidObservationException()

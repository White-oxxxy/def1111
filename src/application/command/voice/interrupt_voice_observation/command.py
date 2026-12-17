from dataclasses import dataclass
from typing import Literal

from src.application.command.observation import ObservationCommand
from src.application.command.voice.interrupt_voice_observation.exception import (
    InvalidObservationException,
)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class InterruptVoiceObservationCommand(ObservationCommand):
    user_id: str
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_observation(InvalidObservationException, self.user_id)

        if self.source != "gateway":
            raise InvalidObservationException()

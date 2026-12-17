from dataclasses import dataclass
from typing import Literal

from src.application.command.voice.observe_voice_state.exception import (
    InvalidObservationException,
)
from src.application.command.voice.state import VoiceStateCommand


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObserveVoiceStateCommand(VoiceStateCommand):
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_state(InvalidObservationException)

        if self.source != "gateway":
            raise InvalidObservationException()

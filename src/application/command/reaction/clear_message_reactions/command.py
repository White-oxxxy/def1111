from dataclasses import dataclass
from typing import Literal

from src.application.command.observation import ObservationCommand
from src.application.command.reaction.clear_message_reactions.exception import (
    InvalidObservationException,
)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ClearMessageReactionsCommand(ObservationCommand):
    channel_id: str
    message_id: str
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_observation(
            InvalidObservationException, self.channel_id, self.message_id
        )

        if self.source != "gateway":
            raise InvalidObservationException()

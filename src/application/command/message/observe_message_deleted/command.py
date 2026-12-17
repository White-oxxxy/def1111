from dataclasses import dataclass
from typing import Literal

from src.application.command.message.observe_message_deleted.exception import (
    InvalidObservationException,
)
from src.application.command.observation import ObservationCommand, valid_id


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObserveMessageDeletedCommand(ObservationCommand):
    channel_id: str
    message_id: str
    author_id: str | None = None
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_observation(
            InvalidObservationException, self.channel_id, self.message_id
        )

        if self.source != "gateway" or (
            self.author_id is not None and not valid_id(self.author_id)
        ):
            raise InvalidObservationException()

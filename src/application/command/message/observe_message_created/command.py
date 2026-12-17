from dataclasses import dataclass
from typing import Literal

from src.application.command.message.observe_message_created.exception import (
    InvalidObservationException,
)
from src.application.command.message.origin import MessageOriginCommand


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObserveMessageCreatedCommand(MessageOriginCommand):
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_origin(InvalidObservationException)

        if self.source != "gateway":
            raise InvalidObservationException()

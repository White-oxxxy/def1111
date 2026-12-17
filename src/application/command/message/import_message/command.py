from dataclasses import dataclass
from typing import Literal

from src.application.command.message.import_message.exception import (
    InvalidObservationException,
)
from src.application.command.message.origin import MessageOriginCommand


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ImportMessageCommand(MessageOriginCommand):
    source: Literal["history"] = "history"

    def __post_init__(self) -> None:
        self._validate_origin(InvalidObservationException)

        if self.source != "history":
            raise InvalidObservationException()

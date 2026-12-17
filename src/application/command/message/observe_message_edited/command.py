from dataclasses import dataclass, field
from typing import Literal

from src.application.command.message.observe_message_edited.exception import (
    InvalidObservationException,
)
from src.application.command.observation import ObservationCommand, valid_id
from src.domain.values.message.base import MessageContentValue


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObserveMessageEditedCommand(ObservationCommand):
    channel_id: str
    message_id: str
    author_id: str | None = None
    content: MessageContentValue | None = field(default=None, repr=False)
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_observation(
            InvalidObservationException, self.channel_id, self.message_id
        )

        if (
            self.source != "gateway"
            or (self.author_id is not None and not valid_id(self.author_id))
            or (
                self.content is not None
                and not isinstance(self.content, MessageContentValue)
            )
        ):
            raise InvalidObservationException()

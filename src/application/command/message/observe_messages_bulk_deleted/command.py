from dataclasses import dataclass
from typing import Literal

from src.application.command.message.observe_messages_bulk_deleted.exception import (
    InvalidObservationException,
)
from src.application.command.observation import ObservationCommand, valid_id


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObserveMessagesBulkDeletedCommand(ObservationCommand):
    channel_id: str
    message_ids: tuple[str, ...]
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_observation(InvalidObservationException, self.channel_id)

        if (
            self.source != "gateway"
            or not isinstance(self.message_ids, tuple)
            or not self.message_ids
            or not all(valid_id(item) for item in self.message_ids)
        ):
            raise InvalidObservationException()

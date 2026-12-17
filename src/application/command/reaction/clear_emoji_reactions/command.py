from dataclasses import dataclass
from typing import Literal

from src.application.command.observation import ObservationCommand
from src.application.command.reaction.clear_emoji_reactions.exception import (
    InvalidObservationException,
)
from src.domain.values.reaction.base import EmojiKeyValue


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ClearEmojiReactionsCommand(ObservationCommand):
    channel_id: str
    message_id: str
    emoji_key: EmojiKeyValue
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_observation(
            InvalidObservationException, self.channel_id, self.message_id
        )

        if self.source != "gateway" or not isinstance(self.emoji_key, EmojiKeyValue):
            raise InvalidObservationException()

from dataclasses import dataclass
from enum import StrEnum

from src.domain.values.base import (
    CompositeValueObject,
    SimpleValueObject,
)
from src.domain.values.reaction.exception import UnexpectedEmojiTypeException
from src.domain.values.user import UserDiscordIdValue


class ReactionType(StrEnum):
    NORMAL = "normal"
    BURST = "burst"


@dataclass(
    frozen=True,
    slots=True,
)
class EmojiKeyValue(SimpleValueObject[str | int]):
    _value: str | int

    def validate(self) -> None:
        if (
            type(self.value) is int 
            and self.value > 0
        ):
            return
            
        if (
            isinstance(self.value, str) 
            and self.value
        ):
            return
            
        raise UnexpectedEmojiTypeException()


@dataclass(
    frozen=True,
    slots=True,
)
class ReactionKeyValue(CompositeValueObject):
    user_discord_id: UserDiscordIdValue
    emoji_key: EmojiKeyValue
    reaction_type: ReactionType

    def validate(self) -> None:
        self.emoji_key.validate()
        self.user_discord_id.validate()
        
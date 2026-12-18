from dataclasses import dataclass
from enum import StrEnum

from src.domain.validators.discord_id import DiscordIdValidator
from src.domain.validators.values import non_blank
from src.domain.values.base import CompositeValueObject
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue
from src.domain.values.reaction.exception import (
    InvalidReactionKeyException,
    UnexpectedEmojiTypeException,
)
from src.domain.values.user import UserDiscordIdValue


class EmojiKind(StrEnum):
    CUSTOM = "custom"
    UNICODE = "unicode"


class ReactionType(StrEnum):
    NORMAL = "normal"
    BURST = "burst"


ReactionStreamKey = tuple[
    GuildDiscordIdValue,
    ChannelDiscordIdValue,
    MessageDiscordIdValue,
]


@dataclass(
    frozen=True,
    slots=True,
)
class EmojiKeyValue(CompositeValueObject):
    kind: EmojiKind
    value: str

    def __post_init__(self) -> None:
        if not isinstance(self.kind, EmojiKind):
            raise UnexpectedEmojiTypeException()

        if not non_blank(self.value):
            raise UnexpectedEmojiTypeException()

        if self.kind is EmojiKind.CUSTOM and not DiscordIdValidator.is_positive_decimal(
            self.value
        ):
            raise UnexpectedEmojiTypeException()


@dataclass(
    frozen=True,
    slots=True,
)
class ReactionKeyValue(CompositeValueObject):
    user_discord_id: UserDiscordIdValue
    emoji_key: EmojiKeyValue
    reaction_type: ReactionType

    def __post_init__(self) -> None:
        if (
            not isinstance(self.user_discord_id, UserDiscordIdValue)
            or not isinstance(self.emoji_key, EmojiKeyValue)
            or not isinstance(self.reaction_type, ReactionType)
        ):
            raise InvalidReactionKeyException()

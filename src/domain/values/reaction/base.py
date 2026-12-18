from dataclasses import dataclass
from enum import StrEnum
from typing import override

from src.domain.values.base import CompositeValueObject
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue
from src.domain.values.reaction.exception import UnexpectedEmojiTypeException
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.validators import non_blank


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

    @override
    def validate(self) -> None:
        if not isinstance(self.kind, EmojiKind):
            raise UnexpectedEmojiTypeException()

        if not non_blank(self.value):
            raise UnexpectedEmojiTypeException()

        if self.kind is EmojiKind.CUSTOM and (
            not self.value.isascii()
            or not self.value.isdecimal()
            or self.value.startswith("0")
        ):
            raise UnexpectedEmojiTypeException()


@dataclass(frozen=True, slots=True)
class ReactionKeyValue(CompositeValueObject):
    user_discord_id: UserDiscordIdValue
    emoji_key: EmojiKeyValue
    reaction_type: ReactionType

    @override
    def validate(self) -> None:
        self.emoji_key.validate()
        self.user_discord_id.validate()

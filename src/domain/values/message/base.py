from dataclasses import dataclass

from src.domain.values.base import CompositeValueObject, StringValue
from src.domain.values.discord_id import DiscordIdValue
from src.domain.values.exception import InvalidValueTypeException
from src.domain.values.message.exception import (
    EmptyMessageContentException,
    UnsupportedCollectionTypeForMediaException,
)
from src.domain.values.message.media import MessageMediaValue


@dataclass(
    frozen=True,
    slots=True,
)
class MessageDiscordIdValue(DiscordIdValue):
    pass


@dataclass(
    frozen=True,
    slots=True,
)
class MessageTextValue(StringValue):
    pass


@dataclass(
    frozen=True,
    slots=True,
)
class MessageContentValue(CompositeValueObject):
    text: MessageTextValue | None = None
    media: tuple[MessageMediaValue, ...] | None = None

    def __post_init__(self) -> None:
        if self.text is None and self.media is None:
            raise EmptyMessageContentException()
        if self.text is not None and not isinstance(self.text, MessageTextValue):
            raise InvalidValueTypeException()
        if self.media is not None:
            if not isinstance(self.media, tuple):
                raise UnsupportedCollectionTypeForMediaException()
            if not all(isinstance(item, MessageMediaValue) for item in self.media):
                raise InvalidValueTypeException()

from dataclasses import dataclass
from enum import StrEnum

from src.domain.values.base import CompositeValueObject, StringValue
from src.domain.values.discord_id import DiscordIdValue
from src.domain.values.exception import InvalidValueTypeException
from src.domain.values.message.exception import (
    UnsupportedMediaKindException,
    UnsupportedMediaSourceException,
)


class MessageMediaKind(StrEnum):
    IMAGE = "image"
    GIF = "gif"
    STICKER = "sticker"


class MessageMediaSource(StrEnum):
    ATTACHMENT = "attachment"
    LINK = "link"
    STICKER = "sticker"


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaDiscordIdValue(DiscordIdValue):
    _value: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaUrlValue(StringValue):
    _value: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaFilenameDiscordValue(StringValue):
    _value: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaContentTypeValue(StringValue):
    _value: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageMediaValue(CompositeValueObject):
    media_discord_id: MediaDiscordIdValue
    kind: MessageMediaKind
    source: MessageMediaSource
    url: MediaUrlValue | None = None
    filename: MediaFilenameDiscordValue | None = None
    content_type: MediaContentTypeValue | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.media_discord_id, MediaDiscordIdValue):
            raise InvalidValueTypeException()

        if not isinstance(self.kind, MessageMediaKind):
            raise UnsupportedMediaKindException()

        if not isinstance(self.source, MessageMediaSource):
            raise UnsupportedMediaSourceException()

        if self.url is not None and not isinstance(self.url, MediaUrlValue):
            raise InvalidValueTypeException()

        if self.filename is not None and not isinstance(
            self.filename, MediaFilenameDiscordValue
        ):
            raise InvalidValueTypeException()

        if self.content_type is not None and not isinstance(
            self.content_type, MediaContentTypeValue
        ):
            raise InvalidValueTypeException()

from dataclasses import dataclass
from enum import StrEnum
from typing import override

from src.domain.values.base import (
    CompositeValueObject,
    SimpleValueObject,
)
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
class MediaDiscordIdValue(SimpleValueObject[str]):
    _value: str

    @override
    def validate(self) -> None:
        return super().validate()


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaUrlValue(SimpleValueObject[str]):
    _value: str

    @override
    def validate(self) -> None:
        return super().validate()


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaFilenameDiscordValue(SimpleValueObject[str]):
    _value: str

    @override
    def validate(self) -> None:
        return super().validate()


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaContentTypeValue(SimpleValueObject[str]):
    _value: str

    @override
    def validate(self) -> None:
        return super().validate()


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

    @override
    def validate(self) -> None:
        self.media_discord_id.validate()

        if not isinstance(self.kind, MessageMediaKind):
            raise UnsupportedMediaKindException()

        if not isinstance(self.source, MessageMediaSource):
            raise UnsupportedMediaSourceException()

        if self.url is not None:
            self.url.validate()

        if self.filename is not None:
            self.filename.validate()

        if self.content_type is not None:
            self.content_type.validate()

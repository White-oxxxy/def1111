from dataclasses import dataclass
from typing import override

from src.domain.values.base import (
    CompositeValueObject,
    SimpleValueObject,
)
from src.domain.values.message.exception import (
    EmptyMessageContentException,
    UnsupportedCollectionTypeForMediaException,
)
from src.domain.values.message.media import MessageMediaValue


@dataclass(
    frozen=True,
    slots=True,
)
class MessageDiscordIdValue(SimpleValueObject[str]):
    _value: str

    @override
    def validate(self) -> None:
        return super().validate()


@dataclass(
    frozen=True,
    slots=True,
)
class MessageTextValue(SimpleValueObject[str]):
    _value: str

    @override
    def validate(self) -> None:
        return super().validate()


@dataclass(
    frozen=True,
    slots=True,
)
class MessageContentValue(CompositeValueObject):
    text: MessageTextValue | None = None
    media: tuple[MessageMediaValue, ...] | None = None

    @override
    def validate(self) -> None:
        if self.media is not None and not isinstance(self.media, tuple):
            raise UnsupportedCollectionTypeForMediaException()

        if self.text is None and self.media is None:
            raise EmptyMessageContentException()

        if self.text is not None:
            self.text.validate()

        if self.media is not None:
            for m in self.media:
                m.validate()

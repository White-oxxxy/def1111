from dataclasses import dataclass
from enum import StrEnum

from src.domain.values.base import SimpleValueObject


@dataclass(
    frozen=True,
    slots=True,
)
class MessageDiscordIdValue(SimpleValueObject[str]):
    _value: str

    def validate(self) -> None:
        return super().validate()


class ContentType(StrEnum):
    JPEG = "image/jpeg"
    PNG = "image/png"
    GIF = "image/gif"
    MP3 = "auidio/mp3"
    MP4 = "video/mp4"


@dataclass(
    frozen=True,
    slots=True,
)
class MessageContentValue(SimpleValueObject[str]):
    _value: str

    def validate(self) -> None:
        return super().validate()
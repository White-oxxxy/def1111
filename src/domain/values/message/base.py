from dataclasses import dataclass
from enum import StrEnum

from src.domain.values.base import SimpleValueObject
from src.domain.values.message.exception import MediaTypeNotExistException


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
        try:
            ContentType(self.value)
        except ValueError:
            raise MediaTypeNotExistException(media_type=self._value)
    
    def as_generic_type(self) -> ContentType:
        media_type = ContentType(self.value)
        
        return media_type
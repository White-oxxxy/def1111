from dataclasses import dataclass, field

from src.application.command.base import BaseCommand
from src.application.command.media.store_message_media.exception import (
    InvalidMediaException,
)
from src.application.command.observation import valid_id
from src.application.ports.media_storage.port import MediaFile
from src.application.ports.media_storage.reference import MediaReference
from src.domain.values.message.media import MessageMediaSource


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class StoreMessageMediaCommand(BaseCommand):
    reference: MediaReference
    media: MediaFile = field(repr=False)

    def __post_init__(self) -> None:
        if (
            not isinstance(self.reference, MediaReference)
            or not valid_id(self.reference.guild_id)
            or not valid_id(self.reference.message_id)
            or not valid_id(self.reference.media_id)
            or self.reference.source not in tuple(MessageMediaSource)
            or not isinstance(self.media, MediaFile)
            or not isinstance(self.media.data, bytes)
            or not self.media.data
            or not isinstance(self.media.content_type, str)
            or not self.media.content_type.strip()
        ):
            raise InvalidMediaException()

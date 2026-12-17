import re
from dataclasses import dataclass
from uuid import UUID

from src.application.command.base import BaseCommand
from src.application.command.media.store_message_media.exception import (
    InvalidMediaException,
)
from src.application.command.observation import valid_id
from src.application.ports.media_storage.metadata import MediaUpload
from src.application.ports.media_storage.reference import MediaReference
from src.domain.values.message.media import MessageMediaSource


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class StoreMessageMediaCommand(BaseCommand):
    observation_id: UUID
    upload: MediaUpload

    def __post_init__(self) -> None:
        upload = self.upload
        if (
            not isinstance(self.observation_id, UUID)
            or not isinstance(upload, MediaUpload)
            or not isinstance(upload.capture_id, UUID)
            or not isinstance(upload.reference, MediaReference)
            or not valid_id(upload.reference.guild_id)
            or not valid_id(upload.reference.message_id)
            or not valid_id(upload.reference.media_id)
            or upload.reference.source not in tuple(MessageMediaSource)
            or not isinstance(upload.content_type, str)
            or not upload.content_type.strip()
            or type(upload.size_bytes) is not int
            or not 0 < upload.size_bytes < 2**63
            or not isinstance(upload.checksum, str)
            or not re.fullmatch("[0-9a-f]{64}", upload.checksum)
        ):
            raise InvalidMediaException()

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum

from src.application.ports.media_storage.reference import MediaReference


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaUpload:
    reference: MediaReference
    content_type: str
    size_bytes: int
    checksum: str


class UploadState(StrEnum):
    PENDING = "PENDING"
    READY = "READY"
    CONFLICT = "CONFLICT"


class MediaFileDataMapper(ABC):
    @abstractmethod
    async def reserve(self, upload: MediaUpload) -> UploadState: ...

    @abstractmethod
    async def mark_ready(self, upload: MediaUpload) -> bool: ...

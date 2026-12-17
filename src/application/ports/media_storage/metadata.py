from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from uuid import UUID

from src.application.ports.media_storage.reference import MediaReference


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaUpload:
    capture_id: UUID
    reference: MediaReference
    content_type: str
    size_bytes: int
    checksum: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaUploadLease:
    upload: MediaUpload
    token: UUID
    attempts: int


class UploadState(StrEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    READY = "READY"
    FAILED = "FAILED"


class MediaReservation(StrEnum):
    CREATED = "CREATED"
    UNCHANGED = "UNCHANGED"
    READY = "READY"
    CONFLICT = "CONFLICT"


class MediaFileDataMapper(ABC):
    @abstractmethod
    async def reserve(self, upload: MediaUpload) -> MediaReservation: ...

    @abstractmethod
    async def claim(self, duration: timedelta) -> MediaUploadLease | None: ...

    @abstractmethod
    async def mark_ready(self, lease: MediaUploadLease) -> bool: ...

    @abstractmethod
    async def record_failure(
        self,
        lease: MediaUploadLease,
        *,
        error_code: str,
        retry_after: timedelta | None,
    ) -> bool: ...

    @abstractmethod
    async def requeue(self, file_id: UUID) -> bool: ...

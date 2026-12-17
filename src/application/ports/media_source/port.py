from abc import ABC, abstractmethod
from uuid import UUID

from src.application.ports.media_storage.port import MediaFile


class MediaSource(ABC):
    @abstractmethod
    async def download(self, capture_id: UUID, *, size_bytes: int) -> MediaFile: ...

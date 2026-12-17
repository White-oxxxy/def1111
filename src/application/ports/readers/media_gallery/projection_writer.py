from abc import ABC, abstractmethod

from src.application.ports.readers.media_gallery.read_model import MessageGallery


class MediaGalleryProjectionWriter(ABC):
    @abstractmethod
    async def save(self, item: MessageGallery, *, version: int) -> None: ...

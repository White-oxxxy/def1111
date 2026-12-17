from abc import abstractmethod

from src.application.ports.readers.base import Reader
from src.application.ports.readers.media_gallery.query import MediaGalleryQuery
from src.application.ports.readers.media_gallery.read_model import GalleryPage


class MediaGalleryReader(Reader):
    @abstractmethod
    async def read(self, query: MediaGalleryQuery) -> GalleryPage: ...

    @abstractmethod
    async def count(self, query: MediaGalleryQuery) -> int: ...

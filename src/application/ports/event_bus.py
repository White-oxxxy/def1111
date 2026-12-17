from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.ports.media_storage.metadata import MediaUpload
from src.domain.event.base import DomainEvent


@dataclass
class EventBus(ABC):
    @abstractmethod
    async def publish(self, event: DomainEvent) -> None: ...

    @abstractmethod
    async def publish_media_stored(self, upload: MediaUpload) -> None: ...

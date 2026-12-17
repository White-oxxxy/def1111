from abc import ABC, abstractmethod

from src.application.ports.readers.message_feed.read_model import MessageReadModel


class MessageProjectionWriter(ABC):
    @abstractmethod
    async def save(self, message: MessageReadModel) -> None: ...

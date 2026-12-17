from abc import abstractmethod

from src.application.ports.readers.base import Reader
from src.application.ports.readers.message_feed.query import MessageFeedQuery
from src.application.ports.readers.message_feed.read_model import MessagePage


class MessageFeedReader(Reader):
    @abstractmethod
    async def read(self, query: MessageFeedQuery) -> MessagePage: ...

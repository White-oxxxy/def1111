from abc import abstractmethod

from src.application.ports.message_feed.query import MessageFeedQuery
from src.application.ports.message_feed.read_model import MessagePage
from src.application.ports.reader.base import Reader


class MessageFeedReader(Reader):
    @abstractmethod
    async def read(self, query: MessageFeedQuery) -> MessagePage: ...

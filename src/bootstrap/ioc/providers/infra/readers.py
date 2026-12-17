from dishka import Provider, Scope, provide

from src.application.ports.readers.message_feed.reader import MessageFeedReader
from src.infra.readers.message import ElasticsearchMessageFeedReader


class ReadersProvider(Provider):
    message_feed = provide(
        ElasticsearchMessageFeedReader,
        provides=MessageFeedReader,
        scope=Scope.REQUEST,
    )

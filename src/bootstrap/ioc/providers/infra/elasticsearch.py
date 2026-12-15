import os
from collections.abc import AsyncIterator

from dishka import Provider, Scope, alias, provide
from elasticsearch import AsyncElasticsearch

from src.application.ports.message_feed.projection_writer import MessageProjectionWriter
from src.application.ports.message_feed.reader import MessageFeedReader
from src.infra.adapters.elasticsearch.adapter import ElasticsearchMessageAdapter
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchConfigurationException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings


class ElasticsearchProvider(Provider):
    @provide(scope=Scope.APP)
    def settings(self) -> ElasticsearchSettings:
        return ElasticsearchSettings(
            url=os.getenv("ELASTICSEARCH_URL", "http://127.0.0.1:9200"),
            index=os.getenv("ELASTICSEARCH_MESSAGE_INDEX", "analytics-messages-v1"),
            api_key=os.getenv("ELASTICSEARCH_API_KEY") or None,
        )

    @provide(scope=Scope.APP)
    async def client(
        self, settings: ElasticsearchSettings
    ) -> AsyncIterator[AsyncElasticsearch]:
        try:
            client = AsyncElasticsearch(settings.url, api_key=settings.api_key)
        except ValueError as err:
            raise ElasticsearchConfigurationException() from err

        try:
            yield client
        finally:
            await client.close()

    adapter = provide(ElasticsearchMessageAdapter, scope=Scope.APP)
    reader = alias(ElasticsearchMessageAdapter, provides=MessageFeedReader)

    @provide(scope=Scope.APP)
    async def writer(
        self, adapter: ElasticsearchMessageAdapter
    ) -> MessageProjectionWriter:
        await adapter.ensure_index()
        return adapter

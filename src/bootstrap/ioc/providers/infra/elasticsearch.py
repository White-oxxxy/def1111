import os
from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from elasticsearch import AsyncElasticsearch

from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchConfigurationException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings


class ElasticsearchProvider(Provider):
    @provide(scope=Scope.APP)
    def settings(self) -> ElasticsearchSettings:
        return ElasticsearchSettings(
            url=os.getenv("ELASTICSEARCH_URL", "http://127.0.0.1:9200"),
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

    adapter = provide(ElasticsearchAdapter, scope=Scope.APP)

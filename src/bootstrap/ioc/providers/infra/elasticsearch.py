import logging
import os
from collections.abc import AsyncIterator

from dishka import (
    Provider,
    Scope,
    provide,
)
from elasticsearch import AsyncElasticsearch

from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchConfigurationException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings
from src.infra.adapters.log.constants import LogType

logger = logging.getLogger(__name__)


class ElasticsearchProvider(Provider):
    @provide(scope=Scope.APP)
    def settings(self) -> ElasticsearchSettings:
        try:
            return ElasticsearchSettings(
                url=os.getenv("ELASTICSEARCH_URL", "http://127.0.0.1:9200"),
                api_key=os.getenv("ELASTICSEARCH_API_KEY") or None,
            )

        except ElasticsearchConfigurationException as err:
            logger.error(
                msg="Elasticsearch provider: invalid settings",
                extra={
                    "error": type(err).__name__,
                    "log_type": LogType.DEV,
                },
            )

            raise

    @provide(scope=Scope.APP)
    async def client(
        self,
        settings: ElasticsearchSettings,
    ) -> AsyncIterator[AsyncElasticsearch]:
        try:
            client = AsyncElasticsearch(
                settings.url,
                api_key=settings.api_key,
            )

        except ValueError as err:
            logger.error(
                msg="Elasticsearch provider: failed to create client",
                extra={
                    "error": type(err).__name__,
                    "log_type": LogType.DEV,
                },
            )

            raise ElasticsearchConfigurationException() from err

        extra = {
            "client_id": id(client),
            "log_type": LogType.DEV,
        }

        try:
            logger.debug(
                msg="Elasticsearch provider: client created",
                extra=extra,
            )

            yield client

        finally:
            try:
                await client.close()

            except Exception as err:
                logger.error(
                    msg="Elasticsearch provider: failed to close client",
                    extra={
                        **extra,
                        "error": type(err).__name__,
                    },
                )

                raise

            logger.debug(
                msg="Elasticsearch provider: client closed",
                extra=extra,
            )

    adapter = provide(
        ElasticsearchAdapter,
        scope=Scope.APP,
    )

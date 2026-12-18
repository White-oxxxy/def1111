import logging
from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from elasticsearch import AsyncElasticsearch

from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.elasticsearch.factory import ElasticsearchClientFactory
from src.infra.adapters.log.constants import LogType

logger = logging.getLogger(__name__)


class ElasticsearchProvider(Provider):
    factory = provide(ElasticsearchClientFactory, scope=Scope.APP)

    @provide(scope=Scope.APP)
    async def client(
        self,
        factory: ElasticsearchClientFactory,
    ) -> AsyncIterator[AsyncElasticsearch]:
        client = factory.create()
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

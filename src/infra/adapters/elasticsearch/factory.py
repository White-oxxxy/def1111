import logging
from dataclasses import dataclass

from elasticsearch import AsyncElasticsearch

from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchConfigurationException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings
from src.infra.adapters.log.constants import LogType

logger = logging.getLogger(__name__)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ElasticsearchClientFactory:
    _settings: ElasticsearchSettings

    def create(self) -> AsyncElasticsearch:
        try:
            return AsyncElasticsearch(
                self._settings.url,
                api_key=self._settings.api_key,
            )

        except ValueError as err:
            logger.error(
                msg="Elasticsearch factory: failed to create client",
                extra={
                    "error": type(err).__name__,
                    "log_type": LogType.DEV,
                },
            )

            raise ElasticsearchConfigurationException() from err

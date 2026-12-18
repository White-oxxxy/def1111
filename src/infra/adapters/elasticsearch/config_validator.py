from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchConfigurationException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings


class ElasticsearchConfigValidator:
    @staticmethod
    def validate(settings: ElasticsearchSettings) -> None:
        if not settings.url.strip():
            raise ElasticsearchConfigurationException()

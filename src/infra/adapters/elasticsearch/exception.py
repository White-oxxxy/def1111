from dataclasses import dataclass

from src.application.ports.message_feed.exception import MessageFeedException
from src.infra.adapters.exception import InfraAdaptersException


@dataclass(frozen=True, slots=True, eq=False)
class ElasticsearchException(MessageFeedException, InfraAdaptersException):
    @property
    def message(self) -> str:
        return "Elasticsearch operation failed"


@dataclass(frozen=True, slots=True, eq=False)
class ElasticsearchConfigurationException(ElasticsearchException):
    @property
    def message(self) -> str:
        return "Invalid Elasticsearch configuration"


@dataclass(frozen=True, slots=True, eq=False)
class ElasticsearchDocumentException(ElasticsearchException):
    @property
    def message(self) -> str:
        return "Invalid Elasticsearch message document"

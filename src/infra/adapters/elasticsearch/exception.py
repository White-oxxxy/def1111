from dataclasses import dataclass

from src.infra.adapters.exception import InfraAdaptersException


@dataclass(frozen=True, slots=True, eq=False)
class ElasticsearchException(InfraAdaptersException):
    def __str__(self) -> str:
        return self.message

    @property
    def message(self) -> str:
        return "Elasticsearch operation failed"


@dataclass(frozen=True, slots=True, eq=False)
class ElasticsearchConfigurationException(ElasticsearchException):
    @property
    def message(self) -> str:
        return "Invalid Elasticsearch configuration"


@dataclass(frozen=True, slots=True, eq=False)
class ElasticsearchVersionConflictException(ElasticsearchException):
    @property
    def message(self) -> str:
        return "Elasticsearch document version conflict"


@dataclass(frozen=True, slots=True, eq=False)
class ElasticsearchBulkException(ElasticsearchException):
    failed_ids: tuple[str, ...]

    @property
    def message(self) -> str:
        return "Elasticsearch bulk operation failed"

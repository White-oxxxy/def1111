import re
from dataclasses import dataclass, field

from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchConfigurationException,
)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ElasticsearchSettings:
    url: str = field(default="http://127.0.0.1:9200", repr=False)
    message_index: str = "analytics-messages-v1"
    analytics_prefix: str = "analytics"
    api_key: str | None = field(default=None, repr=False)


@dataclass(
    frozen=True,
    slots=True,
)
class ElasticsearchIndex:
    name: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,254}", self.name):
            raise ElasticsearchConfigurationException()

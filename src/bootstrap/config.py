from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings
from src.infra.adapters.log.config import LoggingConfig
from src.infra.adapters.media_files.settings import MediaUploadSettings
from src.infra.adapters.media_source.settings import CollectorMediaSettings
from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)
from src.infra.adapters.s3.settings import S3Settings
from src.infra.config_loader import load_config
from src.infra.db.settings import CockroachSettings

type Process = Literal["api", "consumer", "commands", "projections", "outbox", "media"]

_SECTIONS: dict[Process, tuple[str, ...]] = {
    "api": ("logging", "cockroach", "elasticsearch", "s3"),
    "consumer": ("logging", "cockroach", "kafka", "schema_registry"),
    "commands": ("logging", "cockroach"),
    "projections": ("logging", "cockroach", "elasticsearch"),
    "outbox": ("logging", "cockroach", "kafka", "schema_registry"),
    "media": ("logging", "cockroach", "media_upload", "collector", "s3"),
}


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class Config:
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    cockroach: CockroachSettings | None = None
    kafka: KafkaSettings | None = None
    schema_registry: SchemaRegistrySettings | None = None
    elasticsearch: ElasticsearchSettings | None = None
    media_upload: MediaUploadSettings = field(default_factory=MediaUploadSettings)
    s3: S3Settings | None = None
    collector: CollectorMediaSettings | None = None


def load_process_config(process: Process, path: str | Path | None = None) -> Config:
    return load_config(Config, _SECTIONS[process], path)

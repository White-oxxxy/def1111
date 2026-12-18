from dishka import Provider, Scope, provide

from src.bootstrap.config import Config
from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings
from src.infra.adapters.log.config import LoggingConfig
from src.infra.adapters.media_files.settings import MediaUploadSettings
from src.infra.adapters.media_source.exception import (
    CollectorMediaConfigurationException,
)
from src.infra.adapters.media_source.settings import CollectorMediaSettings
from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)
from src.infra.adapters.s3.exception import S3ConfigurationException
from src.infra.adapters.s3.settings import S3Settings
from src.infra.config_loader import ConfigError, load_config
from src.infra.db.settings import CockroachSettings


class ConfigProvider(Provider):
    def __init__(self, config: Config | None = None) -> None:
        super().__init__()
        self._config = config

    @provide(scope=Scope.APP)
    def config(self) -> Config:
        return self._config or load_config(Config)

    @provide(scope=Scope.APP)
    def logging(self, config: Config) -> LoggingConfig:
        return config.logging

    @provide(scope=Scope.APP)
    def cockroach(self, config: Config) -> CockroachSettings:
        if config.cockroach is None:
            raise ConfigError("Missing configuration section cockroach")
        return config.cockroach

    @provide(scope=Scope.APP)
    def kafka(self, config: Config) -> KafkaSettings:
        if config.kafka is None:
            raise ConfigError("Missing configuration section kafka")
        return config.kafka

    @provide(scope=Scope.APP)
    def schema_registry(self, config: Config) -> SchemaRegistrySettings:
        if config.schema_registry is None:
            raise ConfigError("Missing configuration section schema_registry")
        return config.schema_registry

    @provide(scope=Scope.APP)
    def elasticsearch(self, config: Config) -> ElasticsearchSettings:
        if config.elasticsearch is None:
            raise ConfigError("Missing configuration section elasticsearch")
        return config.elasticsearch

    @provide(scope=Scope.APP)
    def media_upload(self, config: Config) -> MediaUploadSettings:
        return config.media_upload

    @provide(scope=Scope.APP)
    def collector(self, config: Config) -> CollectorMediaSettings:
        if config.collector is None:
            raise CollectorMediaConfigurationException()

        return config.collector

    @provide(scope=Scope.APP)
    def s3(self, config: Config) -> S3Settings:
        if config.s3 is None:
            raise S3ConfigurationException()

        return config.s3

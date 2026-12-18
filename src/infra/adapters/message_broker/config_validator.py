from urllib.parse import urlsplit

from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)
from src.infra.exception import ConfigError


class KafkaConfigValidator:
    @staticmethod
    def validate(settings: KafkaSettings) -> None:
        if not settings.client_id.strip():
            raise ConfigError("Invalid kafka.client_id")
        if not settings.bootstrap_servers:
            raise ConfigError("Missing kafka.bootstrap_servers")
        for server in settings.bootstrap_servers:
            try:
                address = urlsplit(f"//{server}")
                port = address.port
            except ValueError:
                raise ConfigError("Invalid kafka.bootstrap_servers") from None
            if (
                not address.hostname
                or not port
                or address.username is not None
                or address.netloc != server
                or "," in server
                or any(c.isspace() for c in server)
            ):
                raise ConfigError("Invalid kafka.bootstrap_servers")
        if bool(settings.sasl_username) != bool(settings.sasl_password):
            raise ConfigError("Set both KAFKA_SASL_USERNAME and KAFKA_SASL_PASSWORD")
        if settings.sasl_username and not settings.sasl_use_ssl:
            raise ConfigError("Kafka SASL/PLAIN requires TLS")
        if settings.partitioner not in ("consistent", "consistent_random"):
            raise ConfigError("Kafka partitioner must use CRC32")
        if not settings.enable_idempotence:
            raise ConfigError("Kafka requires enable_idempotence")
        if settings.acks not in ("all", -1):
            raise ConfigError("Kafka requires acks=all")


class SchemaRegistryConfigValidator:
    @staticmethod
    def validate(settings: SchemaRegistrySettings) -> None:
        try:
            address = urlsplit(settings.url)
            port = address.port
        except ValueError:
            raise ConfigError("Invalid schema_registry.url") from None
        if (
            address.scheme not in ("https", "http")
            or not address.hostname
            or port == 0
            or address.username is not None
            or address.query
            or address.fragment
            or any(c.isspace() for c in settings.url)
        ):
            raise ConfigError("Invalid schema_registry.url")
        if settings.basic_auth_user_info:
            user, _, password = settings.basic_auth_user_info.partition(":")
            if not user or not password:
                raise ConfigError("Invalid SCHEMA_REGISTRY_BASIC_AUTH_USER_INFO")

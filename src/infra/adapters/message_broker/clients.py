from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from faststream.confluent import KafkaBroker
from faststream.security import SASLPlaintext

from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)


def create_kafka_broker(settings: KafkaSettings) -> KafkaBroker:
    security = None
    if settings.sasl_username and settings.sasl_password:
        security = SASLPlaintext(
            username=settings.sasl_username,
            password=settings.sasl_password,
            use_ssl=settings.sasl_use_ssl,
        )

    return KafkaBroker(
        bootstrap_servers=settings.bootstrap_servers,
        client_id=settings.client_id,
        security=security,
        partitioner=settings.partitioner,
        enable_idempotence=settings.enable_idempotence,
        acks=settings.acks,
    )


def create_schema_registry_client(
    settings: SchemaRegistrySettings,
) -> AsyncSchemaRegistryClient:
    config = {"url": settings.url}
    if settings.basic_auth_user_info:
        config["basic.auth.user.info"] = settings.basic_auth_user_info

    return AsyncSchemaRegistryClient(config)

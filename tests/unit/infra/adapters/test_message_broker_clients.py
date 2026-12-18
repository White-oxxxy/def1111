from unittest.mock import patch

from faststream.security import SASLPlaintext

from src.infra.adapters.message_broker import clients
from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)


def test_kafka_sasl_settings() -> None:
    settings = KafkaSettings(
        bootstrap_servers=("one:9093", "two:9093"),
        client_id="analytics-outbox",
        sasl_username="analytics",
        sasl_password="test-password",
        partitioner="consistent",
        acks=-1,
    )

    with patch.object(clients, "KafkaBroker") as broker:
        clients.create_kafka_broker(settings)

    options = broker.call_args.kwargs
    assert options["bootstrap_servers"] == settings.bootstrap_servers
    assert options["client_id"] == settings.client_id
    assert options["partitioner"] == "consistent"
    assert options["enable_idempotence"] is True
    assert options["acks"] == -1
    security = options["security"]
    assert isinstance(security, SASLPlaintext)
    assert security.use_ssl
    assert security.username == "analytics"
    assert security.password == "test-password"


def test_registry_basic_auth() -> None:
    settings = SchemaRegistrySettings(
        url="https://registry", basic_auth_user_info="analytics:test-password"
    )

    with patch.object(clients, "AsyncSchemaRegistryClient") as registry:
        clients.create_schema_registry_client(settings)

    registry.assert_called_once_with(
        {"url": settings.url, "basic.auth.user.info": "analytics:test-password"}
    )

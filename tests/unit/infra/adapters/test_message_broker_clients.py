from unittest.mock import patch

import pytest
from faststream.security import SASLPlaintext

from src.infra.adapters.message_broker import clients
from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)


def test_kafka_sasl_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KAFKA_SASL_USERNAME", "analytics")
    monkeypatch.setenv("KAFKA_SASL_PASSWORD", "test-password")
    settings = KafkaSettings(
        bootstrap_servers=("one:9093", "two:9093"),
        client_id="analytics-outbox",
    )

    with patch.object(clients, "KafkaBroker") as broker:
        clients.create_kafka_broker(settings)

    options = broker.call_args.kwargs
    assert options["bootstrap_servers"] == settings.bootstrap_servers
    assert options["client_id"] == settings.client_id
    security = options["security"]
    assert isinstance(security, SASLPlaintext)
    assert security.use_ssl
    assert security.username == "analytics"
    assert security.password == "test-password"


def test_registry_basic_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "SCHEMA_REGISTRY_BASIC_AUTH_USER_INFO", "analytics:test-password"
    )
    settings = SchemaRegistrySettings(url="https://registry")

    with patch.object(clients, "AsyncSchemaRegistryClient") as registry:
        clients.create_schema_registry_client(settings)

    registry.assert_called_once_with(
        {"url": settings.url, "basic.auth.user.info": "analytics:test-password"}
    )

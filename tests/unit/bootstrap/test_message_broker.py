from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from faststream.confluent import KafkaBroker

from src.bootstrap.ioc.container import create_container
from src.infra.adapters.inbox_outbox.processors.outbox import OutboxProcessor
from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.port import MessageBroker
from src.infra.adapters.message_broker.routing import KafkaEventRouter
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec

pytestmark = pytest.mark.usefixtures("clear_kafka_credentials")


async def test_message_broker_lifetime(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path.write_text("""
[logging]
[cockroach]
host = "database"
database = "analytics"
user = "app"
[kafka]
bootstrap_servers = ["broker:9092"]
[schema_registry]
url = "https://registry"
""")
    monkeypatch.setenv("CONFIG_PATH", str(config_path))
    connect = AsyncMock()
    stop = AsyncMock()
    monkeypatch.setattr(KafkaBroker, "connect", connect)
    monkeypatch.setattr(KafkaBroker, "stop", stop)

    async with create_container(process="outbox") as app:
        codec = await app.get(SchemaRegistryCodec)
        client = await app.get(AsyncSchemaRegistryClient)
        assert codec.client is client
        assert not codec.auto_register
        connect.assert_not_awaited()
        close = AsyncMock(wraps=client.aclose)
        monkeypatch.setattr(client, "aclose", close)

        async with app() as request:
            router = await request.get(KafkaEventRouter)
            processor = await request.get(OutboxProcessor)
            publisher = await request.get(MessageBroker)
            broker = await request.get(KafkaBroker)
            assert isinstance(publisher, FastStreamKafkaAdapter)
            assert publisher.broker is broker
            assert publisher.schema_registry is codec

        async with app() as request:
            assert await request.get(KafkaEventRouter) is router
            assert await request.get(OutboxProcessor) is not processor
            assert await request.get(MessageBroker) is publisher
            assert await request.get(KafkaBroker) is broker
            assert await request.get(AsyncSchemaRegistryClient) is client
            assert await request.get(SchemaRegistryCodec) is codec

        connect.assert_awaited_once()
        stop.assert_not_awaited()
        close.assert_not_awaited()

    stop.assert_awaited_once()
    close.assert_awaited_once()


async def test_consumer_closes_broker_on_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CONFIG_PATH", "config/config.toml")
    stop = AsyncMock()
    monkeypatch.setattr(KafkaBroker, "connect", AsyncMock())
    monkeypatch.setattr(KafkaBroker, "stop", stop)
    with pytest.raises(RuntimeError, match="consumer failed"):
        async with create_container(process="consumer") as app:
            await app.get(KafkaBroker)
            raise RuntimeError("consumer failed")
    stop.assert_awaited_once()

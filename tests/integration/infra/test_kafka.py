import asyncio
import json
from pathlib import Path

import pytest
from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from faststream.confluent import KafkaBroker, KafkaMessage

from src.domain.uuid7 import uuid7_native
from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)
from src.infra.config_loader import load_config
from tests.fixtures.kafka import KafkaEndpoints


async def test_round_trip(kafka: KafkaEndpoints, config_path: Path) -> None:
    config_path.write_text(f"""
[kafka]
bootstrap_servers = {json.dumps(kafka.bootstrap.split(","))}
[schema_registry]
url = {json.dumps(kafka.registry)}
auto_register = true
""")
    settings = load_config(KafkaSettings, "kafka", config_path)
    registry = load_config(SchemaRegistrySettings, "schema_registry", config_path)
    topic = "discord-analytics.registry-test"
    event = EventDeletedIntegrationEvent(
        aggregate_id="123", aggregate_version=42, deleted_event_id=uuid7_native()
    )
    result: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()
    config = {"url": registry.url}
    async with (
        AsyncSchemaRegistryClient(config) as writer,
        AsyncSchemaRegistryClient(config) as reader,
    ):
        broker = KafkaBroker(settings.bootstrap_servers, client_id=settings.client_id)
        adapter = FastStreamKafkaAdapter(
            broker, SchemaRegistryCodec(writer, auto_register=registry.auto_register)
        )
        codec = SchemaRegistryCodec(reader, auto_register=False)

        @broker.subscriber(
            topic,
            group_id=f"registry-test-{event.event_id}",
            auto_offset_reset="earliest",
        )
        async def receive(message: KafkaMessage) -> None:
            raw = message.raw_message
            if isinstance(raw, tuple) or result.done():
                return
            if raw.key() == str(event.event_id).encode():
                result.set_result(message.body)

        async with broker:
            await broker.start()
            await adapter.publish_message(
                key=str(event.event_id), queue_name=topic, p_message=Message(body=event)
            )
            data = await asyncio.wait_for(result, timeout=30)
        schema = await reader.get_latest_version(
            f"{topic}-discord.events.v1.EventDeletedIntegrationEvent"
        )
        assert schema.schema.schema_type == "PROTOBUF"
        if schema.schema_id is None:
            pytest.fail("Registry returned no schema ID")
        assert data[:5] == b"\x00" + schema.schema_id.to_bytes(4, "big")
        assert await codec.decode(topic, data, EventDeletedIntegrationEvent) == event

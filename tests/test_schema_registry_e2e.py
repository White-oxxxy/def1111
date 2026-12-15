import asyncio
import os
from dataclasses import dataclass
from typing import Literal
from unittest import IsolatedAsyncioTestCase, skipUnless

from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from faststream.confluent import KafkaBroker, KafkaMessage

from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


@dataclass(
    frozen=True,
    kw_only=True,
)
class RegistryProbe(BaseIntegrationEvent):
    event_type: Literal["RegistryProbe"] = "RegistryProbe"
    payload: str


@skipUnless(
    os.getenv("RUN_KAFKA_E2E") == "1", "Requires local Kafka and Schema Registry"
)
class SchemaRegistryE2ETests(IsolatedAsyncioTestCase):
    async def test_round_trip(self) -> None:
        topic = "def1111.registry-test"
        event = RegistryProbe(
            aggregate_id="123",
            aggregate_type="Test",
            aggregate_version=42,
            source_context="Test",
            payload="Проверка",
        )

        result: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()
        config = {"url": os.getenv("SCHEMA_REGISTRY_URL", "http://127.0.0.1:8081")}

        async with (
            AsyncSchemaRegistryClient(config) as writer,
            AsyncSchemaRegistryClient(config) as reader,
        ):
            broker = KafkaBroker(os.getenv("KAFKA_BOOTSTRAP_SERVERS", "127.0.0.1:9092"))
            adapter = FastStreamKafkaAdapter(broker, SchemaRegistryCodec(writer))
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
                    key=str(event.event_id),
                    queue_name=topic,
                    p_message=Message(body=event),
                )

                data = await asyncio.wait_for(result, timeout=30)

            schema = await reader.get_latest_version(f"{topic}-RegistryProbe.v1")

            if schema.schema_id is None:
                self.fail("Registry returned no schema ID")

            self.assertEqual(data[:5], b"\x00" + schema.schema_id.to_bytes(4, "big"))
            self.assertEqual(await codec.decode(topic, data, RegistryProbe), event)

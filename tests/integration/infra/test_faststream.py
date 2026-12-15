from faststream.confluent import KafkaBroker, KafkaMessage
from faststream.confluent import TestKafkaBroker as KafkaTestBroker

from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


async def test_faststream_round_trip(
    event: EventDeletedIntegrationEvent, codec: SchemaRegistryCodec
) -> None:
    broker = KafkaBroker()
    received: list[EventDeletedIntegrationEvent] = []

    @broker.subscriber("events")
    async def handler(message: KafkaMessage) -> None:
        received.append(
            await codec.decode("events", message.body, EventDeletedIntegrationEvent)
        )

    async with KafkaTestBroker(broker, connect_only=False):
        adapter = FastStreamKafkaAdapter(broker, codec)
        await adapter.publish_message("123", "events", Message(body=event))
    assert received == [event]

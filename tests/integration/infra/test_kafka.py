import asyncio

import pytest
from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from dishka import AsyncContainer
from faststream.confluent import KafkaBroker, KafkaMessage

from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.observation import (
    MessageObservation,
    MessageObservedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.reaction_observation import (
    ReactionObservation,
)
from src.infra.adapters.message_broker.integration_events.stage_observation import (
    StageObservation,
)
from src.infra.adapters.message_broker.integration_events.voice_observation import (
    VoiceObservation,
)
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.port import MessageBroker
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


async def test_round_trip(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    event: EventDeletedIntegrationEvent,
) -> None:
    await _round_trip(kafka_apps, event)


async def test_collector_message(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    observation: MessageObservedIntegrationEvent,
) -> None:
    await _round_trip(kafka_apps, observation)


async def test_collector_message_change(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    message_change: MessageObservation,
) -> None:
    await _round_trip(kafka_apps, message_change)


async def test_collector_reactions(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    reaction_observation: ReactionObservation,
) -> None:
    await _round_trip(kafka_apps, reaction_observation)


async def test_collector_voice(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    voice_observation: VoiceObservation,
) -> None:
    await _round_trip(kafka_apps, voice_observation)


async def test_collector_stage(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    stage_observation: StageObservation,
) -> None:
    await _round_trip(kafka_apps, stage_observation)


async def _round_trip(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    event: EventDeletedIntegrationEvent
    | MessageObservation
    | VoiceObservation
    | StageObservation
    | ReactionObservation,
) -> None:
    outbox, consumer = kafka_apps
    adapter = await outbox.get(MessageBroker)
    codec = await consumer.get(SchemaRegistryCodec)
    reader = await consumer.get(AsyncSchemaRegistryClient)
    broker = await consumer.get(KafkaBroker)
    topic = "discord-analytics.registry-test"
    result: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()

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

    await broker.start()
    await adapter.publish_message(
        key=str(event.event_id), queue_name=topic, p_message=Message(body=event)
    )
    data = await asyncio.wait_for(result, timeout=30)
    schema = await reader.get_latest_version(
        f"{topic}-discord.events.v1.{type(event).__name__}"
    )
    assert schema.schema.schema_type == "PROTOBUF"
    if schema.schema_id is None:
        pytest.fail("Registry returned no schema ID")
    assert data[:5] == b"\x00" + schema.schema_id.to_bytes(4, "big")
    assert await codec.decode(topic, data, type(event)) == event

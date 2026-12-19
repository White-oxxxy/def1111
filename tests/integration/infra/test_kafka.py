import asyncio
from dataclasses import replace
from uuid import uuid4
from zlib import crc32

import pytest
from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from dishka import AsyncContainer
from faststream.confluent import KafkaBroker, KafkaMessage, Topic

from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.discord_profile import (
    DiscordProfileSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_channel import (
    GuildChannelDeletedIntegrationEvent,
    GuildChannelSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_directory import (
    GuildDirectoryIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_history import (
    GuildMemberRoleRecordedIntegrationEvent,
    GuildMembershipRecordedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_member import (
    GuildMemberSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_role import (
    GuildRoleDeletedIntegrationEvent,
    GuildRoleSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.history_coverage import (
    CollectionCoverageChangedIntegrationEvent,
    GuildHistoryCoverageChangedIntegrationEvent,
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
from src.infra.adapters.message_broker.routing import KafkaEventRouter
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


async def test_round_trip(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    event: EventDeletedIntegrationEvent,
) -> None:
    await _round_trip(kafka_apps, event)


async def test_guild_channel_order(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    guild_channel_snapshot: GuildChannelSnapshotIntegrationEvent,
    guild_channel_deleted: GuildChannelDeletedIntegrationEvent,
) -> None:
    await _round_trip(kafka_apps, guild_channel_snapshot, guild_channel_deleted)


async def test_member_sync_order(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    member_events: tuple[GuildDirectoryIntegrationEvent, ...],
) -> None:
    await _round_trip(kafka_apps, member_events[0], *member_events[1:])


async def test_profile_snapshot(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    profile_snapshot: DiscordProfileSnapshotIntegrationEvent,
) -> None:
    await _round_trip(kafka_apps, profile_snapshot)


async def test_role_order(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    role_events: tuple[
        GuildRoleSnapshotIntegrationEvent, GuildRoleDeletedIntegrationEvent
    ],
) -> None:
    await _round_trip(kafka_apps, *role_events)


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


@pytest.mark.parametrize(
    ("reaction_observation", "message_change"),
    [("added", "bulk_delete")],
    indirect=True,
)
async def test_channel_order(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    observation: MessageObservedIntegrationEvent,
    reaction_observation: ReactionObservation,
    message_change: MessageObservation,
) -> None:
    observation_id = uuid4()
    await _round_trip(
        kafka_apps,
        observation,
        replace(reaction_observation, message_id=observation.message_id),
        replace(
            message_change,
            observation_id=observation_id,
            aggregate_id=str(observation_id),
        ),
    )


async def test_member_history_order(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    member_snapshot: GuildMemberSnapshotIntegrationEvent,
    role_change: GuildMemberRoleRecordedIntegrationEvent,
    member_exit: GuildMembershipRecordedIntegrationEvent,
    corrected_exit: GuildMembershipRecordedIntegrationEvent,
    checkpoint: GuildHistoryCoverageChangedIntegrationEvent,
) -> None:
    await _round_trip(
        kafka_apps,
        member_snapshot,
        role_change,
        member_exit,
        corrected_exit,
        checkpoint,
    )


async def test_collection_recovery(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    recovery: tuple[CollectionCoverageChangedIntegrationEvent, ...],
) -> None:
    await _round_trip(kafka_apps, recovery[0], *recovery[1:])


async def _round_trip(
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
    first: BaseIntegrationEvent,
    *following: BaseIntegrationEvent,
) -> None:
    outbox, consumer = kafka_apps
    adapter = await outbox.get(MessageBroker)
    codec = await consumer.get(SchemaRegistryCodec)
    reader = await consumer.get(AsyncSchemaRegistryClient)
    broker = await consumer.get(KafkaBroker)
    router = await outbox.get(KafkaEventRouter)
    stream, key = router.route(first)
    topic = f"test.{stream}"
    events = (first, *following)
    expected_ids = {str(event.event_id) for event in events}
    received: asyncio.Queue[KafkaMessage] = asyncio.Queue()

    @broker.subscriber(
        Topic(topic, num_partitions=3),
        group_id=f"registry-test-{first.event_id}",
        auto_offset_reset="earliest",
    )
    async def receive(message: KafkaMessage) -> None:
        if message.headers.get("event_id") in expected_ids:
            received.put_nowait(message)

    await broker.start()
    for event in events:
        assert router.route(event) == (stream, key)
        await adapter.publish_message(
            key=key,
            queue_name=topic,
            p_message=Message(body=event, headers={"event_id": str(event.event_id)}),
        )

    previous_offset = -1
    for event in events:
        message = await asyncio.wait_for(received.get(), timeout=30)
        assert message.headers["event_id"] == str(event.event_id)
        raw = message.raw_message
        assert not isinstance(raw, tuple)
        assert raw.key() == key.encode()
        assert raw.partition() == crc32(key.encode()) % 3
        offset = raw.offset()
        assert offset is not None and offset > previous_offset
        previous_offset = offset

        schema = await reader.get_latest_version(
            f"{topic}-discord.events.v1.{type(event).__name__}"
        )
        assert schema.schema.schema_type == "PROTOBUF"
        if schema.schema_id is None:
            pytest.fail("Registry returned no schema ID")
        data = message.body
        assert data[:5] == b"\x00" + schema.schema_id.to_bytes(4, "big")
        assert await codec.decode(topic, data, type(event)) == event

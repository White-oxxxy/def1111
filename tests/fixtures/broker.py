from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from confluent_kafka.schema_registry._async.mock_schema_registry_client import (
    AsyncMockSchemaRegistryClient,
)
from dishka import AsyncContainer
from faststream.confluent import KafkaBroker

from src.domain.uuid7 import uuid7_native
from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_channel import (
    GuildChannelDeletedIntegrationEvent,
    GuildChannelSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.observation import (
    MessageDeletionObservedIntegrationEvent,
    MessageObservation,
    MessageObservedIntegrationEvent,
    MessagesBulkDeletionObservedIntegrationEvent,
    MessageUpdateObservedIntegrationEvent,
    ObservedContent,
)
from src.infra.adapters.message_broker.integration_events.reaction_observation import (
    EmojiReactionClearObservedIntegrationEvent,
    ObservedEmoji,
    ObservedReaction,
    ReactionAdditionObservedIntegrationEvent,
    ReactionClearObservedIntegrationEvent,
    ReactionObservation,
    ReactionRemovalObservedIntegrationEvent,
    ReactionSnapshotObservedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.stage_observation import (
    StageDeletionObservedIntegrationEvent,
    StageInstanceObservedIntegrationEvent,
    StageObservation,
    StageUpdateObservedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.voice_observation import (
    ObservedVoiceFlags,
    VoiceObservation,
    VoiceObservationInterruptedIntegrationEvent,
    VoiceStateObservedIntegrationEvent,
)
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.adapters.observations.factory import MessageCommandFactory


@pytest.fixture
def event() -> EventDeletedIntegrationEvent:
    return EventDeletedIntegrationEvent(
        aggregate_id="123", aggregate_version=42, deleted_event_id=uuid7_native()
    )


@pytest.fixture
async def codec() -> AsyncIterator[SchemaRegistryCodec]:
    async with AsyncMockSchemaRegistryClient({"url": "mock://registry"}) as client:
        yield SchemaRegistryCodec(client)


@pytest.fixture
def publish() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def adapter(publish: AsyncMock, codec: SchemaRegistryCodec) -> FastStreamKafkaAdapter:
    broker = KafkaBroker()
    broker.publish = publish
    return FastStreamKafkaAdapter(broker=broker, schema_registry=codec)


@pytest.fixture
def observation() -> MessageObservedIntegrationEvent:
    observation_id = uuid4()
    now = datetime.now(UTC)
    return MessageObservedIntegrationEvent(
        aggregate_id=str(observation_id),
        observation_id=observation_id,
        source="gateway",
        guild_id="11",
        channel_id="22",
        message_id="18446744073709551615",
        message_type=0,
        observed_at=now,
        sent_at=now - timedelta(days=1),
        author_id="33",
        author_is_bot=False,
    )


@pytest.fixture(params=["update", "delete", "bulk_delete"])
def message_change(
    request: pytest.FixtureRequest, observation: MessageObservedIntegrationEvent
) -> MessageObservation:
    if request.param == "update":
        return MessageUpdateObservedIntegrationEvent(
            aggregate_id=observation.aggregate_id,
            observation_id=observation.observation_id,
            source="gateway",
            observed_at=observation.observed_at,
            guild_id=observation.guild_id,
            channel_id=observation.channel_id,
            message_id=observation.message_id,
            edited_at=observation.observed_at - timedelta(seconds=1),
            author_id=observation.author_id,
            content=ObservedContent(text=""),
        )
    if request.param == "delete":
        return MessageDeletionObservedIntegrationEvent(
            aggregate_id=observation.aggregate_id,
            observation_id=observation.observation_id,
            source="gateway",
            observed_at=observation.observed_at,
            guild_id=observation.guild_id,
            channel_id=observation.channel_id,
            message_id=observation.message_id,
        )

    return MessagesBulkDeletionObservedIntegrationEvent(
        aggregate_id=observation.aggregate_id,
        observation_id=observation.observation_id,
        source="gateway",
        observed_at=observation.observed_at,
        guild_id=observation.guild_id,
        channel_id=observation.channel_id,
        message_ids=(observation.message_id, "22", "22"),
    )


@pytest.fixture
async def message_command_factory(container: AsyncContainer) -> MessageCommandFactory:
    return await container.get(MessageCommandFactory)


@pytest.fixture(
    params=[
        "added",
        "removed",
        "cleared",
        "emoji_cleared",
        "snapshot",
        "empty_snapshot",
    ]
)
def reaction_observation(request: pytest.FixtureRequest) -> ReactionObservation:
    observation_id = uuid4()
    emoji = ObservedEmoji(kind="custom", value="18446744073709551615")
    reaction = ObservedReaction(user_id="44", emoji_key=emoji, reaction_type="burst")
    normal = ObservedReaction(user_id="44", emoji_key=emoji, reaction_type="normal")
    if request.param == "added":
        return ReactionAdditionObservedIntegrationEvent(
            aggregate_id=str(observation_id),
            observation_id=observation_id,
            source="gateway",
            observed_at=datetime.now(UTC),
            guild_id="11",
            channel_id="22",
            message_id="33",
            reaction=reaction,
            message_author_id="55",
        )
    if request.param == "removed":
        return ReactionRemovalObservedIntegrationEvent(
            aggregate_id=str(observation_id),
            observation_id=observation_id,
            source="gateway",
            observed_at=datetime.now(UTC),
            guild_id="11",
            channel_id="22",
            message_id="33",
            reaction=reaction,
        )
    if request.param == "cleared":
        return ReactionClearObservedIntegrationEvent(
            aggregate_id=str(observation_id),
            observation_id=observation_id,
            source="gateway",
            observed_at=datetime.now(UTC),
            guild_id="11",
            channel_id="22",
            message_id="33",
        )
    if request.param == "emoji_cleared":
        return EmojiReactionClearObservedIntegrationEvent(
            aggregate_id=str(observation_id),
            observation_id=observation_id,
            source="gateway",
            observed_at=datetime.now(UTC),
            guild_id="11",
            channel_id="22",
            message_id="33",
            emoji_key=emoji,
        )
    return ReactionSnapshotObservedIntegrationEvent(
        aggregate_id=str(observation_id),
        observation_id=observation_id,
        source="reconciliation",
        observed_at=datetime.now(UTC),
        guild_id="11",
        channel_id="22",
        message_id="33",
        reactions=(normal, reaction) if request.param == "snapshot" else (),
        complete=True,
    )


@pytest.fixture
def connected_voice() -> VoiceStateObservedIntegrationEvent:
    observation_id = uuid4()
    return VoiceStateObservedIntegrationEvent(
        aggregate_id=str(observation_id),
        observation_id=observation_id,
        observed_at=datetime.now(UTC),
        guild_id="11",
        user_id="22",
        source="gateway",
        connected=True,
        channel_id="33",
        flags=ObservedVoiceFlags(
            muted=False,
            deafened=True,
            self_muted=True,
            self_deafened=False,
            suppressed=True,
        ),
    )


@pytest.fixture(
    params=["connected", "disconnected", "snapshot", "absent", "interrupted"]
)
def voice_observation(
    request: pytest.FixtureRequest, connected_voice: VoiceStateObservedIntegrationEvent
) -> VoiceObservation:
    event = connected_voice
    if request.param == "interrupted":
        return VoiceObservationInterruptedIntegrationEvent(
            aggregate_id=event.aggregate_id,
            observation_id=event.observation_id,
            observed_at=event.observed_at,
            guild_id=event.guild_id,
            user_id=event.user_id,
            source="gateway",
        )
    if request.param in ("snapshot", "absent"):
        event = replace(event, source="reconciliation")
    if request.param in ("disconnected", "absent"):
        event = replace(event, connected=False, channel_id=None, flags=None)
    return event


@pytest.fixture
def stage_instance() -> StageInstanceObservedIntegrationEvent:
    observation_id = uuid4()
    return StageInstanceObservedIntegrationEvent(
        aggregate_id=str(observation_id),
        observation_id=observation_id,
        observed_at=datetime.now(UTC),
        guild_id="11",
        channel_id="33",
        stage_instance_id="44",
        source="gateway",
        topic="Эфир",
    )


@pytest.fixture(params=["created", "snapshot", "updated", "deleted"])
def stage_observation(
    request: pytest.FixtureRequest,
    stage_instance: StageInstanceObservedIntegrationEvent,
) -> StageObservation:
    event = stage_instance
    if request.param == "snapshot":
        return replace(event, source="reconciliation")
    if request.param == "updated":
        return StageUpdateObservedIntegrationEvent(
            aggregate_id=event.aggregate_id,
            observation_id=event.observation_id,
            observed_at=event.observed_at,
            guild_id=event.guild_id,
            channel_id=event.channel_id,
            stage_instance_id=event.stage_instance_id,
            source="gateway",
            topic="Вопросы",
        )
    if request.param == "deleted":
        return StageDeletionObservedIntegrationEvent(
            aggregate_id=event.aggregate_id,
            observation_id=event.observation_id,
            observed_at=event.observed_at,
            guild_id=event.guild_id,
            channel_id=event.channel_id,
            stage_instance_id=event.stage_instance_id,
            source="gateway",
        )
    return event


@pytest.fixture
def guild_channel_snapshot() -> GuildChannelSnapshotIntegrationEvent:
    return GuildChannelSnapshotIntegrationEvent(
        aggregate_id=str(uuid4()),
        aggregate_version=1,
        guild_id="11",
        channel_id="22",
        valid_from=datetime(2026, 12, 1, tzinfo=UTC),
        channel_type=0,
    )


@pytest.fixture
def guild_channel_deleted(
    guild_channel_snapshot: GuildChannelSnapshotIntegrationEvent,
) -> GuildChannelDeletedIntegrationEvent:
    snapshot = guild_channel_snapshot
    return GuildChannelDeletedIntegrationEvent(
        aggregate_id=snapshot.aggregate_id,
        aggregate_version=2,
        guild_id=snapshot.guild_id,
        channel_id=snapshot.channel_id,
        valid_from=snapshot.valid_from + timedelta(days=1),
    )

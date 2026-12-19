from dataclasses import replace

import pytest

from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventConversionException,
    IntegrationEventNotRegisteredException,
)
from src.infra.adapters.inbox_outbox.mappers import InboxEventMapper, OutboxEventMapper
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.integration_events.guild_channel import (
    GuildChannelDeletedIntegrationEvent,
    GuildChannelSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.routing import (
    KafkaEventRouter,
    KafkaRoutingError,
)
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


async def test_channel_snapshot_and_deletion(
    guild_channel_snapshot: GuildChannelSnapshotIntegrationEvent,
    guild_channel_deleted: GuildChannelDeletedIntegrationEvent,
    codec: SchemaRegistryCodec,
    incoming: InboxEventMapper,
    outgoing: OutboxEventMapper,
) -> None:
    router = KafkaEventRouter()
    for event in (guild_channel_snapshot, guild_channel_deleted):
        topic, key = router.route(event)
        assert (topic, key) == ("discord.guilddirectory.channels.v1", "11:22")
        data = await codec.encode(topic, event)
        decoded = await codec.decode(topic, data, type(event))
        message = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
        assert message.aggregate_version == event.aggregate_version
        assert incoming.to_event(message) == event
        with pytest.raises(IntegrationEventNotRegisteredException):
            outgoing.to_message(decoded)


@pytest.mark.parametrize("archived", [False, True])
async def test_thread_snapshot(
    guild_channel_snapshot: GuildChannelSnapshotIntegrationEvent,
    codec: SchemaRegistryCodec,
    archived: bool,
) -> None:
    snapshot = guild_channel_snapshot
    thread = replace(
        snapshot,
        channel_type=11,
        channel_id="33",
        parent_id=snapshot.channel_id,
        archived=archived,
        name="Обсуждение",
        channel_created_at=snapshot.valid_from,
    )
    topic, key = KafkaEventRouter().route(thread)
    assert key == "11:33"
    data = await codec.encode(topic, thread)
    assert await codec.decode(topic, data, type(thread)) == thread


def test_snapshot_identity(
    guild_channel_snapshot: GuildChannelSnapshotIntegrationEvent,
    incoming: InboxEventMapper,
) -> None:
    snapshot = guild_channel_snapshot
    router = KafkaEventRouter()
    assert router.route(replace(snapshot, guild_id="44"))[1] == "44:22"
    for event in (replace(snapshot, guild_id=""), replace(snapshot, channel_id="")):
        with pytest.raises(KafkaRoutingError):
            router.route(event)
    message = incoming.to_message(snapshot, subscription=InboxSubscription.COMMAND)
    with pytest.raises(IntegrationEventConversionException):
        incoming.to_event(replace(message, aggregate_version=None))

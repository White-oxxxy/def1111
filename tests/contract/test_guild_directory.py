from dataclasses import replace
from uuid import uuid4

import pytest

from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventConversionException,
    IntegrationEventNotRegisteredException,
)
from src.infra.adapters.inbox_outbox.mappers import InboxEventMapper, OutboxEventMapper
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.integration_events.discord_profile import (
    DiscordProfileSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_directory import (
    GuildDirectoryIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_member import (
    GuildMemberRoles,
    GuildMemberSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.guild_role import (
    GuildRoleDeletedIntegrationEvent,
    GuildRoleSnapshotIntegrationEvent,
)
from src.infra.adapters.message_broker.routing import KafkaEventRouter
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


async def test_member_sync_round_trip(
    member_events: tuple[GuildDirectoryIntegrationEvent, ...],
    codec: SchemaRegistryCodec,
    incoming: InboxEventMapper,
    outgoing: OutboxEventMapper,
) -> None:
    router = KafkaEventRouter()
    for event in member_events:
        topic, key = router.route(event)
        assert (topic, key) == ("discord.guilddirectory.members.v1", "11")
        data = await codec.encode(topic, event)
        decoded = await codec.decode(topic, data, type(event))
        message = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
        assert incoming.to_event(message) == event
        with pytest.raises(IntegrationEventNotRegisteredException):
            outgoing.to_message(decoded)


async def test_profile_and_roles(
    profile_snapshot: DiscordProfileSnapshotIntegrationEvent,
    role_events: tuple[
        GuildRoleSnapshotIntegrationEvent, GuildRoleDeletedIntegrationEvent
    ],
    codec: SchemaRegistryCodec,
    incoming: InboxEventMapper,
    outgoing: OutboxEventMapper,
) -> None:
    router = KafkaEventRouter()
    assert router.route(profile_snapshot) == (
        "discord.guilddirectory.profiles.v1",
        "22",
    )
    for role in role_events:
        assert router.route(role) == ("discord.guilddirectory.roles.v1", "11:33")
    for event in (profile_snapshot, *role_events):
        topic, _ = router.route(event)
        data = await codec.encode(topic, event)
        decoded = await codec.decode(topic, data, type(event))
        message = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)
        assert incoming.to_event(message) == event
        with pytest.raises(IntegrationEventNotRegisteredException):
            outgoing.to_message(decoded)


@pytest.mark.parametrize("banner_hash", [None, "a_global"])
async def test_profile_banner_in_inbox(
    profile_snapshot: DiscordProfileSnapshotIntegrationEvent,
    codec: SchemaRegistryCodec,
    incoming: InboxEventMapper,
    banner_hash: str | None,
) -> None:
    event = replace(profile_snapshot, banner_hash=banner_hash)
    topic, _ = KafkaEventRouter().route(event)

    data = await codec.encode(topic, event)
    decoded = await codec.decode(topic, data, type(event))
    message = incoming.to_message(decoded, subscription=InboxSubscription.COMMAND)

    assert incoming.to_event(message) == event

    if banner_hash is None:
        message.payload.pop("banner_hash", None)
        assert incoming.to_event(message) == event


@pytest.mark.parametrize("roles", [None, GuildMemberRoles(role_ids=())])
async def test_unknown_and_empty_roles(
    member_snapshot: GuildMemberSnapshotIntegrationEvent,
    codec: SchemaRegistryCodec,
    roles: GuildMemberRoles | None,
) -> None:
    event = replace(member_snapshot, roles=roles, nickname=None)
    topic, _ = KafkaEventRouter().route(event)
    data = await codec.encode(topic, event)
    assert await codec.decode(topic, data, type(event)) == event


@pytest.mark.parametrize(
    "field", ["membership_id", "guild_id", "user_id", "valid_from"]
)
def test_missing_member_identity(
    member_snapshot: GuildMemberSnapshotIntegrationEvent,
    incoming: InboxEventMapper,
    field: str,
) -> None:
    message = incoming.to_message(
        member_snapshot, subscription=InboxSubscription.COMMAND
    )
    del message.payload[field]
    with pytest.raises(IntegrationEventConversionException):
        incoming.to_event(message)


def test_same_user_on_another_guild(
    member_snapshot: GuildMemberSnapshotIntegrationEvent,
) -> None:
    other = replace(
        member_snapshot, guild_id="55", aggregate_id=str(uuid4()), membership_id=uuid4()
    )
    router = KafkaEventRouter()
    assert router.route(other) == ("discord.guilddirectory.members.v1", "55")
    assert router.route(other) != router.route(member_snapshot)

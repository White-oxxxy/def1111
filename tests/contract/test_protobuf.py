from dataclasses import fields, replace
from hashlib import sha256
from pathlib import Path
from typing import TypedDict
from uuid import uuid4

import pytest
from google.protobuf.descriptor_pb2 import FileDescriptorSet
from msgspec import toml

from src.domain.event.base import DomainEvent
from src.domain.event.message import MessageCreatedDomainEvent
from src.domain.event.reaction import ReactionStateSnapshotRecordedDomainEvent
from src.domain.event.voice import VoicePresenceDiscoveredDomainEvent
from src.infra.adapters.inbox_outbox.convertors.contracts import (
    create_integration_event_type_map,
)
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventNotRegisteredException,
)
from src.infra.adapters.inbox_outbox.mappers import (
    InboxEventMapper,
    OutboxEventMapper,
)
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.exception import EventDeserializationException
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.media import (
    MediaStagedIntegrationEvent,
    MediaStoredIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.message import (
    MessageContent,
    MessageCreatedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.reaction import (
    ReactionStateSnapshotRecordedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.voice import (
    VoicePresenceDiscoveredIntegrationEvent,
)
from src.infra.adapters.message_broker.protobuf import convertor as protobuf_convertor
from src.infra.adapters.message_broker.routing import KafkaEventRouter
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from tests.factories.events import make_event


class ContractManifest(TypedDict):
    sha256: str
    version: str
    events: dict[str, dict[str, dict[str, str]]]


@pytest.fixture
def manifest() -> ContractManifest:
    path = Path(protobuf_convertor.__file__).with_name("events.lock")
    return toml.decode(path.read_bytes(), type=ContractManifest)


@pytest.mark.parametrize(
    ("domain_type", "contract"),
    [
        pytest.param(domain_type, contract, id=contract.__name__)
        for domain_type, contract in create_integration_event_type_map().items()
    ],
)
async def test_contract_round_trip(
    domain_type: type[DomainEvent],
    contract: type[BaseIntegrationEvent],
    domain: DomainEventIntegrationEventConvertor,
    outgoing: OutboxEventMapper,
    incoming: InboxEventMapper,
    codec: SchemaRegistryCodec,
) -> None:
    event = make_event(domain_type)
    outbox = outgoing.to_message(event)
    published = outgoing.to_event(outbox)
    assert type(published) is contract
    assert published == domain.to_integration_event(event)
    assert published.event_id == event.id
    assert published.event_type == event.type.value
    assert published.aggregate_id == str(event.aggregate_id.value)
    assert published.aggregate_version == 17
    assert published.event_version == 1
    assert "event_version" not in outbox.payload
    assert published.accurate_at == event.created_at
    assert "event_id" not in outbox.payload
    topic, key = KafkaEventRouter().route(published)
    if published.source_context == "Core":
        assert (topic, key) == ("discord.core.events.v1", published.aggregate_id)
    else:
        assert topic == "discord.analytics.activity.v1"
        assert key == f"{published.aggregate_type}:{published.aggregate_id}"
    data = await codec.encode(topic, published)
    schema = await codec.client.get_schema(int.from_bytes(data[1:5], "big"))
    assert schema.schema_type == "PROTOBUF"
    received = await codec.decode(topic, data, contract)
    inbox = incoming.to_message(received, subscription=InboxSubscription.PROJECTION)
    assert inbox.subscription == InboxSubscription.PROJECTION
    assert "subscription" not in inbox.payload
    assert inbox.payload == outbox.payload
    assert incoming.to_event(inbox) == published
    assert await codec.client.get_subjects() == [
        f"{topic}-discord.events.v1.{contract.__name__}"
    ]


def test_pinned_contracts(manifest: ContractManifest) -> None:
    data = Path(protobuf_convertor.__file__).with_name("events.pb").read_bytes()
    assert sha256(data).hexdigest() == manifest["sha256"]
    declared = {
        f"{schema.package}.{message.name}"
        for schema in FileDescriptorSet.FromString(data).file
        for message in schema.message_type
        if message.name.endswith("IntegrationEvent")
    }
    assert declared == {
        f"discord.events.{version}.{name}"
        for version, events in manifest["events"].items()
        for name in events
    }


def test_analytics_event_registration(manifest: ContractManifest) -> None:
    contracts = create_integration_event_type_map()
    published: set[tuple[str, str]] = set()
    for contract in contracts.values():
        defaults = {field.name: field.default for field in fields(contract)}
        version = defaults["event_version"]
        assert type(version) is int and version > 0
        identity = manifest["events"][f"v{version}"][contract.__name__]
        assert identity == {
            key: defaults[key]
            for key in ("source_context", "event_type", "aggregate_type")
        }
        assert (
            contracts.get(identity["source_context"], identity["event_type"], version)
            is contract
        )
        if contracts.can_publish(contract):
            published.add((f"v{version}", contract.__name__))

    assert published == {
        (version, name)
        for version, events in manifest["events"].items()
        for name, identity in events.items()
        if identity["source_context"] in ("Analytics", "Core")
    }


async def test_media_transfer_contracts(
    codec: SchemaRegistryCodec,
    incoming: InboxEventMapper,
    outgoing: OutboxEventMapper,
) -> None:
    capture_id = uuid4()
    staged = MediaStagedIntegrationEvent(
        aggregate_id=str(capture_id),
        capture_id=capture_id,
        observation_id=uuid4(),
        guild_id="11",
        message_id="22",
        media_id="33",
        source="attachment",
        size_bytes=2**40,
        checksum="f" * 64,
        content_type="image/gif",
    )
    stored = MediaStoredIntegrationEvent(
        aggregate_id=staged.aggregate_id,
        capture_id=capture_id,
        guild_id=staged.guild_id,
        message_id=staged.message_id,
        media_id=staged.media_id,
        source=staged.source,
        size_bytes=staged.size_bytes,
        checksum=staged.checksum,
    )
    router = KafkaEventRouter()
    for event in (staged, stored):
        topic, key = router.route(event)
        assert topic == f"discord.{event.source_context.lower()}.media.v1"
        assert key == str(capture_id)
        data = await codec.encode(topic, event)
        assert await codec.decode(topic, data, type(event)) == event

    assert (
        incoming.to_event(
            incoming.to_message(staged, subscription=InboxSubscription.COMMAND)
        )
        == staged
    )
    assert outgoing.to_event(outgoing.to_message(stored)) == stored
    with pytest.raises(IntegrationEventNotRegisteredException):
        _ = outgoing.to_message(staged)


async def test_protobuf_field_presence(
    domain: DomainEventIntegrationEventConvertor, codec: SchemaRegistryCodec
) -> None:
    message = domain.to_integration_event(make_event(MessageCreatedDomainEvent))
    assert isinstance(message, MessageCreatedIntegrationEvent)
    voice = domain.to_integration_event(make_event(VoicePresenceDiscoveredDomainEvent))
    assert isinstance(voice, VoicePresenceDiscoveredIntegrationEvent)
    snapshot = domain.to_integration_event(
        make_event(ReactionStateSnapshotRecordedDomainEvent)
    )
    assert isinstance(snapshot, ReactionStateSnapshotRecordedIntegrationEvent)
    for event in (
        replace(message, content=None, aggregate_version=None),
        replace(message, content=MessageContent(text="", media=None)),
        replace(message, content=MessageContent(media=()), aggregate_version=2**60),
        replace(voice, channel_discord_id=None, occurred_at=None),
        replace(snapshot, reactions=()),
    ):
        data = await codec.encode("presence", event)
        assert await codec.decode("presence", data, type(event)) == event


async def test_wrong_protobuf_contract_is_rejected(
    domain: DomainEventIntegrationEventConvertor, codec: SchemaRegistryCodec
) -> None:
    event = domain.to_integration_event(make_event(MessageCreatedDomainEvent))
    current = await codec.encode("events", event)

    with pytest.raises(EventDeserializationException):
        _ = await codec.decode(
            "events", current, VoicePresenceDiscoveredIntegrationEvent
        )

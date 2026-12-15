import os
import subprocess
import sys
from dataclasses import dataclass, fields, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, override
from unittest import IsolatedAsyncioTestCase, skipUnless

from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from confluent_kafka.schema_registry._async.mock_schema_registry_client import (
    AsyncMockSchemaRegistryClient,
)
from dishka import make_async_container

from src.bootstrap.ioc.container import create_container
from src.bootstrap.ioc.providers.infra.convertors import (
    ConvertorsProvider,
)
from src.domain.event.base import DomainEvent
from src.domain.event.message import MessageCreatedDomainEvent
from src.domain.event.reaction import ReactionStateSnapshotRecordedDomainEvent
from src.domain.event.voice import VoicePresenceDiscoveredDomainEvent
from src.domain.uuid7 import uuid7_native
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.entity import EntityIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import (
    MessageContentValue,
    MessageDiscordIdValue,
    MessageTextValue,
)
from src.domain.values.message.media import (
    MediaContentTypeValue,
    MediaDiscordIdValue,
    MediaFilenameDiscordValue,
    MediaUrlValue,
    MessageMediaKind,
    MessageMediaSource,
    MessageMediaValue,
)
from src.domain.values.reaction.base import (
    EmojiKeyValue,
    EmojiKind,
    ReactionKeyValue,
    ReactionType,
)
from src.domain.values.stage.base import (
    StageInstanceDiscordIdValue,
    StageInstanceTopicNameValue,
)
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.voice.base import VoiceFlagsValue
from src.domain.values.webhook import WebhookDiscordIdValue
from src.infra.adapters.inbox_outbox.convertors.contracts import (
    IntegrationEventTypeMap,
)
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.inbox import (
    IntegrationEventInboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.domain import (
    DomainEventOutboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.integration import (
    OutboxMessageIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.exception.convertor import ConvertorException
from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventAlreadyRegisteredException,
    IntegrationEventConversionException,
    IntegrationEventNotRegisteredException,
    InvalidIntegrationEventContractException,
)
from src.infra.adapters.message_broker.exception import EventDeserializationException
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.message import (
    MessageContent,
    MessageCreatedIntegrationEvent,
    MessageIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.reaction import (
    ReactionStateSnapshotRecordedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.voice import (
    VoicePresenceDiscoveredIntegrationEvent,
)
from src.infra.adapters.message_broker.protobuf import convertor as protobuf_convertor
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from tests.ioc.integration_events import EmptyEventTypeMapProvider


def make_event[T: DomainEvent](event_type: type[T]) -> T:
    now = datetime.now(UTC)
    emoji = EmojiKeyValue(EmojiKind.CUSTOM, "123")
    reaction = ReactionKeyValue(UserDiscordIdValue("1"), emoji, ReactionType.BURST)
    unicode_reaction = ReactionKeyValue(
        UserDiscordIdValue("2"),
        EmojiKeyValue(EmojiKind.UNICODE, "👍"),
        ReactionType.NORMAL,
    )
    media = MessageMediaValue(
        media_discord_id=MediaDiscordIdValue(_value="321"),
        kind=MessageMediaKind.GIF,
        source=MessageMediaSource.ATTACHMENT,
        url=MediaUrlValue(_value="https://example.org/a.gif"),
        filename=MediaFilenameDiscordValue(_value="a.gif"),
        content_type=MediaContentTypeValue(_value="image/gif"),
    )

    values = {
        "deleted_event_id": uuid7_native(),
        "guild_discord_id": GuildDiscordIdValue("11"),
        "channel_discord_id": ChannelDiscordIdValue("22"),
        "previous_channel_discord_id": ChannelDiscordIdValue("33"),
        "message_discord_id": MessageDiscordIdValue("44"),
        "observed_at": now,
        "occurred_at": now - timedelta(seconds=1),
        "sent_at": now - timedelta(seconds=2),
        "edited_at": now,
        "content": MessageContentValue(text=MessageTextValue("Привет"), media=(media,)),
        "author_discord_id": UserDiscordIdValue("55"),
        "webhook_discord_id": WebhookDiscordIdValue("66"),
        "user_discord_id": UserDiscordIdValue("77"),
        "message_author_discord_id": UserDiscordIdValue("88"),
        "reaction": reaction,
        "emoji": emoji,
        "reactions": frozenset((reaction, unicode_reaction)),
        "voice_flags": VoiceFlagsValue(muted=True, suppressed=True),
        "stage_instance_discord_id": StageInstanceDiscordIdValue("99"),
        "topic": StageInstanceTopicNameValue("Тема"),
    }

    payload = {
        field.name: values[field.name]
        for field in fields(event_type)
        if field.init and field.name not in ("aggregate_id", "aggregate_version")
    }

    return event_type(
        aggregate_id=EntityIdValue(uuid7_native()),
        aggregate_version=AggregateVersion(17),
        **payload,
    )


class IntegrationEventTests(IsolatedAsyncioTestCase):
    @override
    async def asyncSetUp(self) -> None:
        container = create_container()
        self.addAsyncCleanup(container.close)
        self.contracts = await container.get(IntegrationEventTypeMap)
        self.domain = await container.get(DomainEventIntegrationEventConvertor)
        self.writer = await container.get(DomainEventOutboxMessageConvertor)
        self.reader = await container.get(OutboxMessageIntegrationEventConvertor)
        self.incoming = await container.get(IntegrationEventInboxMessageConvertor)

    async def test_all_contracts_round_trip(self) -> None:
        client = AsyncMockSchemaRegistryClient({"url": "mock://registry"})
        self.addAsyncCleanup(client.aclose)
        codec = SchemaRegistryCodec(client)

        self.assertEqual(len(self.contracts), 22)

        for domain_type, contract in self.contracts.items():
            with self.subTest(contract=contract.__name__):
                event = make_event(domain_type)
                outbox = self.writer.to_message(event)
                published = self.reader.to_event(outbox)

                self.assertIs(type(published), contract)
                self.assertEqual(
                    published,
                    self.domain.to_integration_event(event),
                )
                self.assertEqual(published.event_id, event.id)
                self.assertEqual(published.event_type, event.type.value)
                self.assertEqual(published.aggregate_id, str(event.aggregate_id.value))
                self.assertEqual(published.aggregate_version, 17)
                self.assertEqual(published.event_version, 1)
                self.assertNotIn("event_version", outbox.payload)
                self.assertEqual(published.accurate_at, event.created_at)
                self.assertNotIn("event_id", outbox.payload)

                data = await codec.encode("contracts", published)
                schema = await client.get_schema(int.from_bytes(data[1:5], "big"))
                self.assertEqual(schema.schema_type, "PROTOBUF")
                received = await codec.decode("contracts", data, contract)
                inbox = self.incoming.to_message(received)

                self.assertEqual(inbox.payload, outbox.payload)
                self.assertEqual(self.incoming.to_event(inbox), published)

        self.assertEqual(len(await client.get_subjects()), 22)

    def test_compiled_protobuf_contracts_are_current(self) -> None:
        root = Path(protobuf_convertor.__file__).parent
        sources = sorted(root.glob("v*/*.proto"))

        with TemporaryDirectory() as directory:
            output = Path(directory) / "events.pb"
            subprocess.run(
                [
                    Path(sys.executable).with_name("protoc"),
                    f"-I{root}",
                    f"--descriptor_set_out={output}",
                    *sources,
                ],
                check=True,
            )
            self.assertEqual(output.read_bytes(), (root / "events.pb").read_bytes())

    async def test_protobuf_field_presence(self) -> None:
        client = AsyncMockSchemaRegistryClient({"url": "mock://registry"})
        self.addAsyncCleanup(client.aclose)
        codec = SchemaRegistryCodec(client)
        message = self.domain.to_integration_event(
            make_event(MessageCreatedDomainEvent)
        )
        assert isinstance(message, MessageCreatedIntegrationEvent)
        voice = self.domain.to_integration_event(
            make_event(VoicePresenceDiscoveredDomainEvent)
        )
        assert isinstance(voice, VoicePresenceDiscoveredIntegrationEvent)
        snapshot = self.domain.to_integration_event(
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
            with self.subTest(event_type=event.event_type):
                data = await codec.encode("presence", event)
                self.assertEqual(
                    await codec.decode("presence", data, type(event)), event
                )

    async def test_wrong_protobuf_contract_is_rejected(self) -> None:
        client = AsyncMockSchemaRegistryClient({"url": "mock://registry"})
        self.addAsyncCleanup(client.aclose)
        codec = SchemaRegistryCodec(client)
        event = self.domain.to_integration_event(make_event(MessageCreatedDomainEvent))
        current = await codec.encode("events", event)

        with self.assertRaises(EventDeserializationException):
            _ = await codec.decode(
                "events", current, VoicePresenceDiscoveredIntegrationEvent
            )

    def test_partial_content(self) -> None:
        event = make_event(MessageCreatedDomainEvent)
        converted = self.domain.to_integration_event(event)
        assert isinstance(converted, MessageCreatedIntegrationEvent)
        assert converted.content and converted.content.media

        self.assertEqual(converted.content.media[0].kind, "gif")
        self.assertEqual(converted.content.media[0].filename, "a.gif")
        self.assertEqual(converted.content.text, "Привет")

        event.content = MessageContentValue(text=MessageTextValue(""))
        message = self.writer.to_message(event)
        self.assertEqual(message.payload["content"], {"text": "", "media": None})

        event.content = MessageContentValue(media=())
        message = self.writer.to_message(event)
        self.assertEqual(message.payload["content"], {"text": None, "media": []})

    def test_snapshot_is_ordered(self) -> None:
        event = make_event(ReactionStateSnapshotRecordedDomainEvent)
        converted = self.domain.to_integration_event(event)
        assert isinstance(converted, ReactionStateSnapshotRecordedIntegrationEvent)
        self.assertEqual(
            [item.user_discord_id for item in converted.reactions], ["1", "2"]
        )
        self.assertEqual(converted.reactions[0].reaction_type, "burst")
        self.assertEqual(converted.reactions[1].emoji_key.value, "👍")

    def test_payload_cannot_replace_metadata(self) -> None:
        outbox = self.writer.to_message(make_event(MessageCreatedDomainEvent))
        tampered = replace(
            outbox, payload={**outbox.payload, "event_id": str(uuid7_native())}
        )

        with self.assertRaises(IntegrationEventConversionException):
            _ = self.reader.to_event(tampered)

    def test_unknown_contract_and_invalid_payload(self) -> None:
        outbox = self.writer.to_message(make_event(MessageCreatedDomainEvent))

        with self.assertRaises(IntegrationEventNotRegisteredException):
            _ = self.reader.to_event(
                replace(outbox, source_context="Unknown"),
            )

        with self.assertRaises(IntegrationEventConversionException):
            _ = self.reader.to_event(
                replace(outbox, payload={}),
            )

    @skipUnless(os.getenv("RUN_KAFKA_E2E") == "1", "Requires Schema Registry")
    async def test_real_registry_contracts(self) -> None:
        config = {"url": os.getenv("SCHEMA_REGISTRY_URL", "http://127.0.0.1:8081")}
        topic = "def1111.contracts-test"

        async with (
            AsyncSchemaRegistryClient(config) as writer,
            AsyncSchemaRegistryClient(config) as reader,
        ):
            producer = SchemaRegistryCodec(writer)
            consumer = SchemaRegistryCodec(reader, auto_register=False)

            for domain_type, contract in self.contracts.items():
                with self.subTest(contract=contract.__name__):
                    event = self.domain.to_integration_event(make_event(domain_type))
                    data = await producer.encode(topic, event)
                    self.assertEqual(
                        await consumer.decode(topic, data, contract), event
                    )

    def test_map_registration_and_conflicts(self) -> None:
        contracts = IntegrationEventTypeMap()
        key = ("Analytics", "analytics.message.created", 1)

        contracts.register(MessageCreatedDomainEvent, MessageCreatedIntegrationEvent)
        contracts.register(MessageCreatedDomainEvent, MessageCreatedIntegrationEvent)

        self.assertIn(key, contracts)
        self.assertIs(contracts.get(*key), MessageCreatedIntegrationEvent)
        self.assertIs(
            contracts.get_by_domain(MessageCreatedDomainEvent),
            MessageCreatedIntegrationEvent,
        )

        with self.assertRaises(IntegrationEventAlreadyRegisteredException):
            contracts.register(
                ReactionStateSnapshotRecordedDomainEvent, MessageCreatedIntegrationEvent
            )

        with self.assertRaises(IntegrationEventAlreadyRegisteredException):
            contracts.register(
                MessageCreatedDomainEvent, ReactionStateSnapshotRecordedIntegrationEvent
            )

        self.assertEqual(len(contracts), 1)
        self.assertNotIn(
            ("Analytics", "analytics.reaction.snapshot_recorded", 1), contracts
        )

        with self.assertRaises(IntegrationEventNotRegisteredException):
            _ = contracts.get_by_domain(ReactionStateSnapshotRecordedDomainEvent)

    def test_invalid_contract_is_a_convertor_error(self) -> None:
        contracts = IntegrationEventTypeMap()

        with self.assertRaises(ConvertorException) as caught:
            contracts.register(MessageCreatedDomainEvent, BaseIntegrationEvent)

        self.assertIsInstance(
            caught.exception, InvalidIntegrationEventContractException
        )
        self.assertEqual(len(contracts), 0)

    async def test_contract_versions_and_container_isolation(self) -> None:
        @dataclass(frozen=True, slots=True, kw_only=True)
        class AdditionalEvent(MessageIntegrationEvent):
            event_type: Literal["test.additional"] = "test.additional"

        @dataclass(frozen=True, slots=True, kw_only=True)
        class AdditionalEventV2(AdditionalEvent):
            event_version: int = 2

        container = make_async_container(
            ConvertorsProvider(),
            EmptyEventTypeMapProvider(),
        )
        self.addAsyncCleanup(container.close)
        contracts = await container.get(IntegrationEventTypeMap)
        writer = await container.get(DomainEventOutboxMessageConvertor)
        reader = await container.get(OutboxMessageIntegrationEventConvertor)
        incoming = await container.get(IntegrationEventInboxMessageConvertor)
        event = make_event(MessageCreatedDomainEvent)

        with self.assertRaises(IntegrationEventNotRegisteredException):
            _ = writer.to_message(event)

        contracts.register(MessageCreatedDomainEvent, AdditionalEvent)
        previous = writer.to_message(event)
        contracts.register(MessageCreatedDomainEvent, AdditionalEventV2)
        contracts.register(MessageCreatedDomainEvent, AdditionalEvent)

        current = writer.to_message(event)
        published = reader.to_event(current)
        inbox = incoming.to_message(published)

        self.assertIs(type(reader.to_event(previous)), AdditionalEvent)
        self.assertIs(type(published), AdditionalEventV2)
        self.assertEqual(current.event_version, 2)
        self.assertEqual(inbox.event_version, 2)
        self.assertEqual(incoming.to_event(inbox), published)
        self.assertIs(
            type(self.domain.to_integration_event(event)),
            MessageCreatedIntegrationEvent,
        )

        with self.assertRaises(IntegrationEventNotRegisteredException):
            _ = reader.to_event(replace(current, event_version=3))

        with self.assertRaises(IntegrationEventConversionException):
            _ = reader.to_event(replace(current, payload={"event_version": 1}))

    def test_invalid_and_conflicting_versions(self) -> None:
        @dataclass(frozen=True, slots=True, kw_only=True)
        class InvalidVersion(MessageCreatedIntegrationEvent):
            event_version: int = 0

        @dataclass(frozen=True, slots=True, kw_only=True)
        class DuplicateVersion(MessageCreatedIntegrationEvent):
            event_version: int = 1

        with self.assertRaises(InvalidIntegrationEventContractException):
            self.contracts.register(MessageCreatedDomainEvent, InvalidVersion)

        with self.assertRaises(IntegrationEventAlreadyRegisteredException):
            self.contracts.register(MessageCreatedDomainEvent, DuplicateVersion)

        self.assertIs(
            self.contracts.get_by_domain(MessageCreatedDomainEvent),
            MessageCreatedIntegrationEvent,
        )

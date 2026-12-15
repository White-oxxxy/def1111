from dataclasses import dataclass, replace
from functools import cached_property
from typing import Annotated, Literal
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock

import msgspec
from confluent_kafka.schema_registry._async.mock_schema_registry_client import (
    AsyncMockSchemaRegistryClient,
)
from confluent_kafka.schema_registry.error import SchemaRegistryError
from faststream.confluent import (
    KafkaBroker,
    KafkaMessage,
)
from faststream.confluent import (
    TestKafkaBroker as KafkaTestBroker,
)
from httpx2 import ConnectError

from src.infra.adapters.log.constants import LogType
from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.exception import (
    EventDeserializationException,
    EventSerializationException,
    IncorrectMessageBodyException,
    MessagePublishException,
    SchemaCompatibilityException,
    SchemaNotFoundException,
    SchemaRegistrationException,
    SchemaRegistryException,
    SchemaRegistryRequestException,
    SchemaRegistryUnavailableException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


@dataclass(
    frozen=True,
    kw_only=True,
)
class MessageCreated(BaseIntegrationEvent):
    event_type: Literal["MessageCreated"] = "MessageCreated"
    channel_id: Annotated[str, msgspec.Meta(min_length=1)]


class SchemaRegistryTests(IsolatedAsyncioTestCase):
    event: MessageCreated = MessageCreated(
        aggregate_id="123",
        aggregate_type="Message",
        aggregate_version=42,
        source_context="Analytics",
        channel_id="456",
    )

    @cached_property
    def codec(self) -> SchemaRegistryCodec:
        client = AsyncMockSchemaRegistryClient({"url": "mock://registry"})
        self.addAsyncCleanup(client.aclose)

        return SchemaRegistryCodec(client=client)

    @cached_property
    def publish(self) -> AsyncMock:
        return AsyncMock()

    @cached_property
    def adapter(self) -> FastStreamKafkaAdapter:
        broker = KafkaBroker()
        broker.publish = self.publish

        return FastStreamKafkaAdapter(
            broker=broker,
            schema_registry=self.codec,
        )

    async def test_legacy_and_versioned_contracts(self) -> None:
        @dataclass(frozen=True, kw_only=True)
        class MessageCreatedV2(MessageCreated):
            event_version: int = 2

        data = await self.codec.encode("events", self.event)
        body = msgspec.json.decode(data[5:], type=dict[str, object])
        self.assertEqual(body.pop("event_version"), 1)
        legacy = data[:5] + msgspec.json.encode(body)

        self.assertEqual(
            await self.codec.decode("events", legacy, MessageCreated), self.event
        )

        with self.assertRaises(EventDeserializationException):
            _ = await self.codec.decode("events", legacy, MessageCreatedV2)

        with self.assertRaises(EventSerializationException):
            _ = await self.codec.encode("events", replace(self.event, event_version=2))

        event = MessageCreatedV2(
            aggregate_id="123",
            aggregate_type="Message",
            source_context="Analytics",
            channel_id="456",
        )
        data = await self.codec.encode("events", event)
        self.assertEqual(
            await self.codec.decode("events", data, MessageCreatedV2), event
        )

        with self.assertRaises(EventDeserializationException):
            _ = await self.codec.decode("events", data, MessageCreated)

    async def test_faststream_round_trip(self) -> None:
        broker = KafkaBroker()
        received: list[MessageCreated] = []

        @broker.subscriber("events")
        async def handler(message: KafkaMessage) -> None:
            received.append(
                await self.codec.decode("events", message.body, MessageCreated)
            )

        async with KafkaTestBroker(broker, connect_only=False):
            adapter = FastStreamKafkaAdapter(broker, self.codec)
            await adapter.publish_message("123", "events", Message(body=self.event))
        self.assertEqual(received, [self.event])

    async def test_publish_and_read(self) -> None:
        message = Message(
            body=self.event,
            partition=2,
            timestamp_ms=1234,
            headers={"trace": "abc"},
        )

        await self.adapter.publish_message(
            key="ключ",
            queue_name="events",
            p_message=message,
        )

        data = await self.codec.encode("events", self.event)

        self.publish.assert_awaited_once_with(
            data,
            topic="events",
            key="ключ".encode(),
            partition=2,
            timestamp_ms=1234,
            headers={"trace": "abc"},
            no_confirm=False,
        )

        registered = await self.codec.client.get_latest_version(
            "events-MessageCreated.v1"
        )

        if registered.schema_id is None:
            self.fail("Registry returned no schema ID")

        self.assertEqual(data[:5], b"\x00" + registered.schema_id.to_bytes(4, "big"))

        reader = SchemaRegistryCodec(
            client=self.codec.client,
            auto_register=False,
        )

        self.assertEqual(
            await reader.decode("events", data, MessageCreated), self.event
        )
        self.assertEqual(await reader.encode("events", self.event), data)

        _ = await self.codec.encode("other", self.event)

        self.assertCountEqual(
            await self.codec.client.get_subjects(),
            ["events-MessageCreated.v1", "other-MessageCreated.v1"],
        )

    async def test_unknown_schema_prevents_publish(self) -> None:
        self.codec.auto_register = False

        with (
            self.assertLogs(SchemaRegistryCodec.__module__, level="ERROR"),
            self.assertRaises(SchemaNotFoundException) as caught,
        ):
            await self.adapter.publish_message(None, "events", Message(body=self.event))

        self.assertIsInstance(caught.exception.__cause__, SchemaRegistryError)
        self.assertEqual(caught.exception.http_status_code, 404)
        self.publish.assert_not_awaited()

    async def test_invalid_payload_prevents_publish(self) -> None:
        event = MessageCreated(
            aggregate_id="123",
            aggregate_type="Message",
            source_context="Analytics",
            channel_id="",
        )

        with (
            self.assertLogs(SchemaRegistryCodec.__module__, level="ERROR"),
            self.assertRaises(EventSerializationException),
        ):
            await self.adapter.publish_message(None, "events", Message(body=event))

        self.publish.assert_not_awaited()

    async def test_missing_id_is_not_regenerated(self) -> None:
        data = await self.codec.encode("events", self.event)
        payload = msgspec.json.decode(data[5:], type=dict[str, object])
        del payload["event_id"]

        with (
            self.assertLogs(SchemaRegistryCodec.__module__, level="ERROR"),
            self.assertRaises(EventDeserializationException),
        ):
            _ = await self.codec.decode(
                "events", data[:5] + msgspec.json.encode(payload), MessageCreated
            )

    async def test_bytes_are_unchanged(self) -> None:
        await self.adapter.publish_message(None, "events", Message(body=b"raw"))

        self.publish.assert_awaited_once_with(
            b"raw",
            topic="events",
            key=None,
            partition=None,
            timestamp_ms=None,
            headers=None,
            no_confirm=False,
        )
        self.assertEqual(await self.codec.client.get_subjects(), [])

    async def test_event_requires_registry(self) -> None:
        self.adapter.schema_registry = None

        with (
            self.assertLogs(FastStreamKafkaAdapter.__module__, level="WARNING"),
            self.assertRaises(IncorrectMessageBodyException),
        ):
            await self.adapter.publish_message(None, "events", Message(body=self.event))

        self.publish.assert_not_awaited()

    async def test_event_logs(self) -> None:
        with self.assertLogs(SchemaRegistryCodec.__module__, level="DEBUG") as logs:
            data = await self.codec.encode(topic="events", event=self.event)

            _ = await self.codec.decode(
                topic="events",
                data=data,
                event_type=MessageCreated,
            )

        self.assertEqual(len(logs.records), 2)

        for record in logs.records:
            self.assertLessEqual(
                {
                    "event_id": self.event.event_id,
                    "event_name": "MessageCreated",
                    "topic": "events",
                    "log_type": LogType.DEV,
                }.items(),
                vars(record).items(),
            )

    async def test_decode_error_excludes_payload(self) -> None:
        data = await self.codec.encode(topic="events", event=self.event)
        payload = msgspec.json.decode(data[5:], type=dict[str, object])
        payload["channel_id"] = ["private value"]

        with (
            self.assertLogs(SchemaRegistryCodec.__module__, level="ERROR") as logs,
            self.assertRaises(EventDeserializationException),
        ):
            _ = await self.codec.decode(
                topic="events",
                data=data[:5] + msgspec.json.encode(payload),
                event_type=MessageCreated,
            )

        self.assertNotIn("private value", str(vars(logs.records[0])))
        self.assertNotIn("private value", str(logs.output))

    async def test_publish_error_is_logged_and_propagated(self) -> None:
        message = Message(body=b"raw")
        self.publish.side_effect = RuntimeError("Broker unavailable")

        with (
            self.assertLogs(FastStreamKafkaAdapter.__module__, level="ERROR") as logs,
            self.assertRaises(MessagePublishException) as caught,
        ):
            await self.adapter.publish_message(
                key=None,
                queue_name="events",
                p_message=message,
            )

        self.assertIsInstance(caught.exception.__cause__, RuntimeError)
        self.assertEqual(caught.exception.message_id, message.id)
        self.assertLessEqual(
            {
                "message_id": message.id,
                "topic": "events",
                "error": "Broker unavailable",
                "log_type": LogType.DEV,
            }.items(),
            vars(logs.records[0]).items(),
        )

    async def test_registry_failures_prevent_publish(self) -> None:
        cases: tuple[tuple[int, type[SchemaRegistryException]], ...] = (
            (403, SchemaRegistryRequestException),
            (409, SchemaCompatibilityException),
            (422, SchemaRegistrationException),
            (429, SchemaRegistryUnavailableException),
            (503, SchemaRegistryUnavailableException),
        )

        for status, expected in cases:
            with self.subTest(status=status):
                cause = SchemaRegistryError(status, status * 100, "private value")
                self.codec.client.register_schema_full_response = AsyncMock(
                    side_effect=cause
                )

                with (
                    self.assertLogs(SchemaRegistryCodec.__module__, level="ERROR"),
                    self.assertRaises(expected) as caught,
                ):
                    await self.adapter.publish_message(
                        key=None,
                        queue_name="events",
                        p_message=Message(body=self.event),
                    )

                self.assertIs(caught.exception.__cause__, cause)
                self.assertEqual(caught.exception.error_code, cause.error_code)
                self.assertEqual(caught.exception.topic, "events")
                self.assertNotIn("private value", str(caught.exception))
                self.publish.assert_not_awaited()

    async def test_registry_unavailable_on_read(self) -> None:
        data = await self.codec.encode(topic="events", event=self.event)
        cause = ConnectError("Connection refused")
        self.codec.client.get_schema = AsyncMock(side_effect=cause)

        with (
            self.assertLogs(SchemaRegistryCodec.__module__, level="ERROR"),
            self.assertRaises(SchemaRegistryUnavailableException) as caught,
        ):
            _ = await self.codec.decode(
                topic="events",
                data=data,
                event_type=MessageCreated,
            )

        self.assertIs(caught.exception.__cause__, cause)

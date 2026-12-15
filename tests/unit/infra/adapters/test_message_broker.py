from dataclasses import replace
from unittest.mock import AsyncMock

import pytest
from confluent_kafka.schema_registry.error import SchemaRegistryError

from src.infra.adapters.log.constants import LogType
from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.exception import (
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
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.message import Message
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


async def test_publish_and_read(
    adapter: FastStreamKafkaAdapter,
    event: EventDeletedIntegrationEvent,
    publish: AsyncMock,
    codec: SchemaRegistryCodec,
) -> None:
    message = Message(
        body=event, partition=2, timestamp_ms=1234, headers={"trace": "abc"}
    )
    await adapter.publish_message(key="ключ", queue_name="events", p_message=message)
    data = await codec.encode("events", event)
    publish.assert_awaited_once_with(
        data,
        topic="events",
        key="ключ".encode(),
        partition=2,
        timestamp_ms=1234,
        headers={"trace": "abc"},
        no_confirm=False,
    )
    registered = await codec.client.get_latest_version(
        "events-discord.events.v1.EventDeletedIntegrationEvent"
    )
    if registered.schema_id is None:
        pytest.fail("Registry returned no schema ID")
    assert data[:5] == b"\x00" + registered.schema_id.to_bytes(4, "big")
    reader = SchemaRegistryCodec(client=codec.client, auto_register=False)
    assert await reader.decode("events", data, EventDeletedIntegrationEvent) == event
    assert await reader.encode("events", event) == data
    _ = await codec.encode("other", event)
    assert sorted(await codec.client.get_subjects()) == sorted(
        [
            "events-discord.events.v1.EventDeletedIntegrationEvent",
            "other-discord.events.v1.EventDeletedIntegrationEvent",
        ]
    )


async def test_unknown_schema_prevents_publish(
    adapter: FastStreamKafkaAdapter,
    event: EventDeletedIntegrationEvent,
    publish: AsyncMock,
    codec: SchemaRegistryCodec,
    caplog: pytest.LogCaptureFixture,
) -> None:
    codec.auto_register = False

    with pytest.raises(SchemaNotFoundException) as caught:
        await adapter.publish_message(None, "events", Message(body=event))
    assert isinstance(caught.value.__cause__, SchemaRegistryError)
    assert caught.value.http_status_code == 404
    publish.assert_not_awaited()
    assert (SchemaRegistryCodec.__module__, "ERROR") in [
        (record.name, record.levelname) for record in caplog.records
    ]


async def test_invalid_payload_prevents_publish(
    adapter: FastStreamKafkaAdapter,
    event: EventDeletedIntegrationEvent,
    publish: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    event = replace(event, aggregate_version=2**63)

    with pytest.raises(EventSerializationException):
        await adapter.publish_message(None, "events", Message(body=event))
    publish.assert_not_awaited()
    assert (SchemaRegistryCodec.__module__, "ERROR") in [
        (record.name, record.levelname) for record in caplog.records
    ]


async def test_bytes_are_unchanged(
    adapter: FastStreamKafkaAdapter, publish: AsyncMock, codec: SchemaRegistryCodec
) -> None:
    await adapter.publish_message(None, "events", Message(body=b"raw"))
    publish.assert_awaited_once_with(
        b"raw",
        topic="events",
        key=None,
        partition=None,
        timestamp_ms=None,
        headers=None,
        no_confirm=False,
    )
    assert await codec.client.get_subjects() == []


async def test_event_requires_registry(
    adapter: FastStreamKafkaAdapter,
    event: EventDeletedIntegrationEvent,
    publish: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    adapter.schema_registry = None

    with pytest.raises(IncorrectMessageBodyException):
        await adapter.publish_message(None, "events", Message(body=event))
    publish.assert_not_awaited()
    assert (FastStreamKafkaAdapter.__module__, "WARNING") in [
        (record.name, record.levelname) for record in caplog.records
    ]


async def test_publish_error_is_logged_and_propagated(
    adapter: FastStreamKafkaAdapter,
    publish: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    message = Message(body=b"raw")
    publish.side_effect = RuntimeError("Broker unavailable")
    with (
        caplog.at_level("ERROR", logger=FastStreamKafkaAdapter.__module__),
        pytest.raises(MessagePublishException) as caught,
    ):
        await adapter.publish_message(key=None, queue_name="events", p_message=message)
    assert isinstance(caught.value.__cause__, RuntimeError)
    assert caught.value.message_id == message.id
    assert {
        "message_id": message.id,
        "topic": "events",
        "error": "Broker unavailable",
        "log_type": LogType.DEV,
    }.items() <= vars(caplog.records[0]).items()


@pytest.mark.parametrize(
    ("status", "expected"),
    (
        (403, SchemaRegistryRequestException),
        (409, SchemaCompatibilityException),
        (422, SchemaRegistrationException),
        (429, SchemaRegistryUnavailableException),
        (503, SchemaRegistryUnavailableException),
    ),
)
async def test_registry_failures_prevent_publish(
    status: int,
    expected: type[SchemaRegistryException],
    adapter: FastStreamKafkaAdapter,
    event: EventDeletedIntegrationEvent,
    publish: AsyncMock,
    codec: SchemaRegistryCodec,
    caplog: pytest.LogCaptureFixture,
) -> None:
    cause = SchemaRegistryError(status, status * 100, "private value")
    codec.client.register_schema_full_response = AsyncMock(side_effect=cause)

    with pytest.raises(expected) as caught:
        await adapter.publish_message(
            key=None, queue_name="events", p_message=Message(body=event)
        )
    assert caught.value.__cause__ is cause
    assert caught.value.error_code == cause.error_code
    assert caught.value.topic == "events"
    assert "private value" not in str(caught.value)
    publish.assert_not_awaited()
    assert (SchemaRegistryCodec.__module__, "ERROR") in [
        (record.name, record.levelname) for record in caplog.records
    ]

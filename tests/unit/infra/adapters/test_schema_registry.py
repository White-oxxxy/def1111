from dataclasses import replace
from unittest.mock import AsyncMock

import pytest
from httpx2 import ConnectError

from src.infra.adapters.log.constants import LogType
from src.infra.adapters.message_broker.exception import (
    EventDeserializationException,
    EventSerializationException,
    SchemaRegistryUnavailableException,
)
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.protobuf.convertor import ProtobufEventConvertor
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


async def test_contract_version_mismatch(
    event: EventDeletedIntegrationEvent, codec: SchemaRegistryCodec
) -> None:
    with pytest.raises(EventSerializationException):
        _ = await codec.encode("events", replace(event, event_version=2))


@pytest.mark.parametrize(
    "name", ["event_id", "event_type", "event_version", "accurate_at"]
)
async def test_missing_metadata_is_not_regenerated(
    name: str,
    event: EventDeletedIntegrationEvent,
    codec: SchemaRegistryCodec,
    caplog: pytest.LogCaptureFixture,
) -> None:
    data = await codec.encode("events", event)
    message_type = ProtobufEventConvertor.message_type(EventDeletedIntegrationEvent, 1)
    assert data[5] == 0
    message = message_type.FromString(data[6:])
    message.ClearField(name)

    with pytest.raises(EventDeserializationException):
        _ = await codec.decode(
            "events",
            data[:6] + message.SerializeToString(),
            EventDeletedIntegrationEvent,
        )
    assert (SchemaRegistryCodec.__module__, "ERROR") in [
        (record.name, record.levelname) for record in caplog.records
    ]


async def test_event_logs(
    event: EventDeletedIntegrationEvent,
    codec: SchemaRegistryCodec,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level("DEBUG", logger=SchemaRegistryCodec.__module__):
        data = await codec.encode(topic="events", event=event)
        _ = await codec.decode(
            topic="events", data=data, event_type=EventDeletedIntegrationEvent
        )
    assert len(caplog.records) == 2
    for record in caplog.records:
        assert {
            "event_id": event.event_id,
            "event_name": "EventDeletedIntegrationEvent",
            "topic": "events",
            "log_type": LogType.DEV,
        }.items() <= vars(record).items()


async def test_decode_error_excludes_payload(
    event: EventDeletedIntegrationEvent,
    codec: SchemaRegistryCodec,
    caplog: pytest.LogCaptureFixture,
) -> None:
    data = await codec.encode(topic="events", event=event)
    with (
        caplog.at_level("ERROR", logger=SchemaRegistryCodec.__module__),
        pytest.raises(EventDeserializationException),
    ):
        _ = await codec.decode(
            topic="events",
            data=data[:6] + b"private value",
            event_type=EventDeletedIntegrationEvent,
        )
    assert "private value" not in str(vars(caplog.records[0]))
    assert "private value" not in str(caplog.text)


async def test_registry_unavailable_on_read(
    event: EventDeletedIntegrationEvent,
    codec: SchemaRegistryCodec,
    caplog: pytest.LogCaptureFixture,
) -> None:
    data = await codec.encode(topic="events", event=event)
    cause = ConnectError("Connection refused")
    codec.client.get_schema = AsyncMock(side_effect=cause)

    with pytest.raises(SchemaRegistryUnavailableException) as caught:
        _ = await codec.decode(
            topic="events", data=data, event_type=EventDeletedIntegrationEvent
        )
    assert caught.value.__cause__ is cause
    assert (SchemaRegistryCodec.__module__, "ERROR") in [
        (record.name, record.levelname) for record in caplog.records
    ]

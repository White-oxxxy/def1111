from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import pytest
from confluent_kafka.schema_registry._async.mock_schema_registry_client import (
    AsyncMockSchemaRegistryClient,
)
from faststream.confluent import KafkaBroker

from src.domain.uuid7 import uuid7_native
from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec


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

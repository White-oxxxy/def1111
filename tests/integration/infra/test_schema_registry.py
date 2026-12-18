from dishka import AsyncContainer

from src.infra.adapters.inbox_outbox.convertors.contracts import IntegrationEventTypeMap
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from tests.factories.events import make_event


async def test_real_registry_contracts(
    contracts: IntegrationEventTypeMap,
    domain: DomainEventIntegrationEventConvertor,
    kafka_apps: tuple[AsyncContainer, AsyncContainer],
) -> None:
    topic = "discord-analytics.contracts-test"
    outbox, consumer = kafka_apps
    writer = await outbox.get(SchemaRegistryCodec)
    reader = await consumer.get(SchemaRegistryCodec)
    assert writer.client is not reader.client
    assert writer.auto_register
    assert not reader.auto_register

    for domain_type, contract in contracts.items():
        event = domain.to_integration_event(make_event(domain_type))
        data = await writer.encode(topic, event)
        assert await reader.decode(topic, data, contract) == event

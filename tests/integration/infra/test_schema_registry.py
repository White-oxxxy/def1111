from confluent_kafka.schema_registry import AsyncSchemaRegistryClient

from src.infra.adapters.inbox_outbox.convertors.contracts import IntegrationEventTypeMap
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from tests.factories.events import make_event
from tests.fixtures.kafka import KafkaEndpoints


async def test_real_registry_contracts(
    contracts: IntegrationEventTypeMap,
    domain: DomainEventIntegrationEventConvertor,
    kafka: KafkaEndpoints,
) -> None:
    config = {"url": kafka.registry}
    topic = "discord-analytics.contracts-test"
    async with (
        AsyncSchemaRegistryClient(config) as writer,
        AsyncSchemaRegistryClient(config) as reader,
    ):
        producer = SchemaRegistryCodec(writer)
        consumer = SchemaRegistryCodec(reader, auto_register=False)
        for domain_type, contract in contracts.items():
            event = domain.to_integration_event(make_event(domain_type))
            data = await producer.encode(topic, event)
            assert await consumer.decode(topic, data, contract) == event

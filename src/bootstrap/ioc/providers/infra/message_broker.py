from collections.abc import AsyncIterator

from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from dishka import Provider, Scope, provide
from faststream.confluent import KafkaBroker

from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.clients import (
    create_kafka_broker,
    create_schema_registry_client,
)
from src.infra.adapters.message_broker.port import MessageBroker
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.adapters.message_broker.settings import (
    KafkaSettings,
    SchemaRegistrySettings,
)


class MessageBrokerProvider(Provider):
    @provide(scope=Scope.APP)
    async def kafka(self, settings: KafkaSettings) -> AsyncIterator[KafkaBroker]:
        async with create_kafka_broker(settings) as broker:
            yield broker

    @provide(scope=Scope.APP)
    async def schema_registry(
        self, settings: SchemaRegistrySettings
    ) -> AsyncIterator[AsyncSchemaRegistryClient]:
        async with create_schema_registry_client(settings) as client:
            yield client

    @provide(scope=Scope.APP)
    def codec(
        self, client: AsyncSchemaRegistryClient, settings: SchemaRegistrySettings
    ) -> SchemaRegistryCodec:
        return SchemaRegistryCodec(client, auto_register=settings.auto_register)

    @provide(scope=Scope.APP)
    def message_broker(
        self, codec: SchemaRegistryCodec, broker: KafkaBroker
    ) -> MessageBroker:
        return FastStreamKafkaAdapter(broker, codec)

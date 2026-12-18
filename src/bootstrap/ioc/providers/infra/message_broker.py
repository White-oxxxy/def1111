from collections.abc import AsyncIterator

from confluent_kafka.schema_registry import AsyncSchemaRegistryClient
from dishka import Provider, Scope, provide
from faststream.confluent import KafkaBroker

from src.infra.adapters.message_broker.adapter import FastStreamKafkaAdapter
from src.infra.adapters.message_broker.factory import (
    KafkaBrokerFactory,
    SchemaRegistryClientFactory,
)
from src.infra.adapters.message_broker.port import MessageBroker
from src.infra.adapters.message_broker.routing import KafkaEventRouter
from src.infra.adapters.message_broker.schema_registry import SchemaRegistryCodec
from src.infra.adapters.message_broker.settings import SchemaRegistrySettings


class MessageBrokerProvider(Provider):
    kafka_factory = provide(KafkaBrokerFactory, scope=Scope.APP)
    registry_factory = provide(SchemaRegistryClientFactory, scope=Scope.APP)
    router = provide(KafkaEventRouter, scope=Scope.APP)

    @provide(scope=Scope.APP)
    async def kafka(self, factory: KafkaBrokerFactory) -> AsyncIterator[KafkaBroker]:
        async with factory.create() as broker:
            yield broker

    @provide(scope=Scope.APP)
    async def schema_registry(
        self, factory: SchemaRegistryClientFactory
    ) -> AsyncIterator[AsyncSchemaRegistryClient]:
        async with factory.create() as client:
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

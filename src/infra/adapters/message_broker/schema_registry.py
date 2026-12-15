import logging
from dataclasses import dataclass, field, fields
from functools import cache
from typing import cast

import msgspec
from confluent_kafka.schema_registry import (
    AsyncSchemaRegistryClient,
    topic_record_subject_name_strategy,
)
from confluent_kafka.schema_registry.error import OAuthTokenError, SchemaRegistryError
from confluent_kafka.schema_registry.json_schema import (
    AsyncJSONDeserializer,
    AsyncJSONDeserializerBuilder,
    AsyncJSONSerializer,
    AsyncJSONSerializerBuilder,
)
from confluent_kafka.serialization import (
    MessageField,
    SerializationContext,
    SerializationError,
)
from httpx2 import TransportError

from src.infra.adapters.log.constants import LogType
from src.infra.adapters.message_broker.exception import (
    EventDeserializationException,
    EventSerializationException,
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
from src.infra.adapters.message_broker.integration_events.convertor import (
    IntegrationEventConvertor,
)

logger = logging.getLogger(__name__)

_METADATA = ("event_id", "event_type", "accurate_at")


@cache
def _contract_version(event_type: type[BaseIntegrationEvent]) -> int:
    version = next(
        item.default for item in fields(event_type) if item.name == "event_version"
    )

    if type(version) is not int or version < 1:
        raise SerializationError("Invalid contract version")

    return version


def event_schema(event_type: type[BaseIntegrationEvent]) -> str:
    schema = msgspec.json.schema(event_type)
    version = _contract_version(event_type)
    schema["title"] = f"{event_type.__name__}.v{version}"

    required = cast(list[str], schema["$defs"][event_type.__name__]["required"])

    schema["$defs"][event_type.__name__]["properties"]["event_version"]["enum"] = [
        version
    ]

    if version != 1 and "event_version" not in required:
        required.append("event_version")

    for name in _METADATA:
        if name not in required:
            required.append(name)

    return msgspec.json.encode(schema).decode()


def _registry_exception(
    err: Exception,
    topic: str,
    event_name: str,
    *,
    fallback: type[SchemaRegistryException],
    registering: bool = False,
) -> SchemaRegistryException:
    if isinstance(err, SchemaRegistryError):
        status = err.http_status_code
        exception: type[SchemaRegistryException]

        if status == 404:
            exception = SchemaNotFoundException

        elif status == 409:
            exception = SchemaCompatibilityException

        elif status in (408, 429) or status >= 500:
            exception = SchemaRegistryUnavailableException

        elif registering and status not in (401, 403):
            exception = SchemaRegistrationException

        else:
            exception = SchemaRegistryRequestException

        return exception(
            topic=topic,
            event_name=event_name,
            http_status_code=status,
            error_code=err.error_code,
        )

    if isinstance(err, (TransportError, ConnectionError, TimeoutError)):
        return SchemaRegistryUnavailableException(topic=topic, event_name=event_name)

    if isinstance(err, OAuthTokenError):
        return SchemaRegistryRequestException(
            topic=topic,
            event_name=event_name,
            http_status_code=err.status_code,
        )

    return fallback(topic=topic, event_name=event_name)


@dataclass
class SchemaRegistryCodec:
    client: AsyncSchemaRegistryClient
    auto_register: bool = True
    _serializers: dict[type[BaseIntegrationEvent], AsyncJSONSerializer] = field(
        default_factory=dict,
        init=False,
    )
    _deserializer: AsyncJSONDeserializer | None = field(
        default=None,
        init=False,
    )

    async def _get_serializer(
        self,
        event_type: type[BaseIntegrationEvent],
    ) -> AsyncJSONSerializer:
        if event_type not in self._serializers:
            builder = AsyncJSONSerializerBuilder(
                schema=event_schema(event_type),
                schema_registry_client=self.client,
                serializer_config={
                    "subject.name.strategy": topic_record_subject_name_strategy,
                    "auto.register.schemas": self.auto_register,
                },
            )

            self._serializers[event_type], _ = await builder.build({}, is_key=False)

        return self._serializers[event_type]

    async def _get_deserializer(self) -> AsyncJSONDeserializer:
        if self._deserializer is None:
            builder = AsyncJSONDeserializerBuilder(
                schema_registry_client=self.client,
                deserializer_config={
                    "subject.name.strategy": topic_record_subject_name_strategy,
                },
            )

            self._deserializer, _ = await builder.build({}, is_key=False)

        return self._deserializer

    async def encode(
        self,
        topic: str,
        event: BaseIntegrationEvent,
    ) -> bytes:
        try:
            if type(
                event.event_version
            ) is not int or event.event_version != _contract_version(type(event)):
                raise SerializationError("Unexpected contract version")

            serializer = await self._get_serializer(event_type=type(event))

            data = await serializer(
                IntegrationEventConvertor.to_dict(event),
                SerializationContext(topic, MessageField.VALUE),
            )

            if data is None:
                raise SerializationError("Expected an integration event")

        except Exception as err:
            error = _registry_exception(
                err=err,
                topic=topic,
                event_name=type(event).__name__,
                fallback=EventSerializationException,
                registering=self.auto_register,
            )

            logger.error(
                msg="Schema Registry: failed to encode event",
                extra={
                    "topic": topic,
                    "event_id": event.event_id,
                    "event_name": type(event).__name__,
                    "error": type(error).__name__,
                    "error_code": error.error_code,
                    "log_type": LogType.DEV,
                },
            )

            raise error from err

        else:
            logger.debug(
                msg="Schema Registry: event encoded",
                extra={
                    "topic": topic,
                    "event_id": event.event_id,
                    "event_name": type(event).__name__,
                    "log_type": LogType.DEV,
                },
            )

            return data

    async def decode[T: BaseIntegrationEvent](
        self,
        topic: str,
        data: bytes,
        event_type: type[T],
    ) -> T:
        try:
            deserializer = await self._get_deserializer()

            value = cast(
                object,
                await deserializer(
                    data,
                    SerializationContext(topic, MessageField.VALUE),
                ),
            )

            if not isinstance(value, dict) or not all(
                key in value for key in _METADATA
            ):
                raise SerializationError("Missing integration event metadata")

            payload = cast(dict[str, object], value)
            version = payload.get("event_version", 1)

            if type(version) is not int or version != _contract_version(event_type):
                raise SerializationError("Unexpected contract version")

            event: T = IntegrationEventConvertor.from_dict(payload, event_type)

        except Exception as err:
            error = _registry_exception(
                err=err,
                topic=topic,
                event_name=event_type.__name__,
                fallback=EventDeserializationException,
            )

            logger.error(
                msg="Schema Registry: failed to decode event",
                extra={
                    "topic": topic,
                    "event_name": event_type.__name__,
                    "error": type(error).__name__,
                    "error_code": error.error_code,
                    "log_type": LogType.DEV,
                },
            )

            raise error from err

        else:
            logger.debug(
                msg="Schema Registry: event decoded",
                extra={
                    "topic": topic,
                    "event_id": event.event_id,
                    "event_name": event_type.__name__,
                    "log_type": LogType.DEV,
                },
            )

            return event

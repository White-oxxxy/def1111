from collections.abc import Callable
from dataclasses import fields
from datetime import UTC, datetime
from functools import cache
from typing import cast

from adaptix import P, Retort, dumper, name_mapping
from adaptix.load_error import LoadError

from src.infra.adapters.inbox_outbox.convertors.contracts import (
    IntegrationEventTypeMap,
)
from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventConversionException,
    IntegrationEventNotRegisteredException,
)
from src.infra.adapters.inbox_outbox.message import InboxMessage, OutboxMessage
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.convertor import (
    IntegrationEventConvertor,
)


class IntegrationEventMessageConvertor:
    _METADATA: frozenset[str] = frozenset(
        field.name for field in fields(BaseIntegrationEvent)
    )

    @staticmethod
    def _event_time(value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)

        return value.isoformat()

    _retort: Retort = IntegrationEventConvertor.retort.extend(
        recipe=[
            name_mapping(
                InboxMessage,
                skip=["id", "subscription", "status", "processed_at"],
                map={"created_at": "accurate_at"},
                extra_out="payload",
            ),
            name_mapping(
                OutboxMessage,
                skip=["id", "status", "published_at"],
                map={"created_at": "accurate_at"},
                extra_out="payload",
            ),
            dumper(
                P[InboxMessage].created_at | P[OutboxMessage].created_at, _event_time
            ),
        ],
    )

    @staticmethod
    @cache
    def _payload_dumper(
        event_class: type[BaseIntegrationEvent],
    ) -> Callable[[BaseIntegrationEvent], object]:
        retort = IntegrationEventConvertor.retort.extend(
            recipe=[
                name_mapping(
                    event_class, skip=IntegrationEventMessageConvertor._METADATA
                )
            ],
        )

        return retort.get_dumper(event_class)

    def __init__(self, event_type_map: IntegrationEventTypeMap) -> None:
        self._event_type_map = event_type_map

    def validate(self, event: BaseIntegrationEvent, *, outgoing: bool = False) -> None:
        event_class = self._event_type_map.get(
            source_context=event.source_context,
            event_type=event.event_type,
            event_version=event.event_version,
        )

        if event_class is not type(event) or (
            outgoing and not self._event_type_map.can_publish(event_class)
        ):
            raise IntegrationEventNotRegisteredException(event_name=event.event_type)

    @staticmethod
    def payload(event: BaseIntegrationEvent) -> dict[str, object]:
        try:
            dump = IntegrationEventMessageConvertor._payload_dumper(type(event))

            return cast(dict[str, object], dump(event))

        except Exception as err:
            raise IntegrationEventConversionException(event_id=event.event_id) from err

    def to_event(self, message: InboxMessage | OutboxMessage) -> BaseIntegrationEvent:
        event_type = self._event_type_map.get(
            source_context=message.source_context,
            event_type=message.event_type,
            event_version=message.event_version,
        )

        if IntegrationEventMessageConvertor._METADATA.intersection(message.payload):
            raise IntegrationEventConversionException(event_id=message.event_id)

        try:
            data = cast(
                dict[str, object],
                IntegrationEventMessageConvertor._retort.dump(message),
            )

            return IntegrationEventConvertor.from_dict(data, event_type)

        except LoadError as err:
            raise IntegrationEventConversionException(
                event_id=message.event_id
            ) from err

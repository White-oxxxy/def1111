from dataclasses import fields
from datetime import UTC, datetime

from src.domain.event.base import DomainEvent
from src.domain.event_store.base import DomainEventTypeMap
from src.infra.db.exception import (
    DomainEventConversionException,
    ModelConversionException,
)
from src.infra.db.models.event_store import DomainEventModel


def string_value(value: object) -> str:
    if not isinstance(value, str):
        raise ModelConversionException()

    return value


def utc_timestamp(value: datetime) -> str:
    if value.utcoffset() is None:
        raise ModelConversionException()

    return value.astimezone(UTC).isoformat()


DOMAIN_METADATA = frozenset(field.name for field in fields(DomainEvent))


class DomainEventModelValidator:
    def __init__(self, event_type_map: DomainEventTypeMap) -> None:
        self._event_type_map = event_type_map

    def validate(self, event: DomainEvent) -> None:
        event_class = self._event_type_map.get(event.type.value, event.version)

        if event_class is not type(event):
            raise DomainEventConversionException(event_id=event.id)

    def resolve(self, model: DomainEventModel) -> type[DomainEvent]:
        event_class = self._event_type_map.get(model.event_type, model.schema_version)

        if not isinstance(model.payload, dict) or DOMAIN_METADATA.intersection(
            model.payload
        ):
            raise DomainEventConversionException(event_id=model.event_id)

        return event_class

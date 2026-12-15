from dataclasses import (
    dataclass,
    field,
)
from uuid import UUID

from src.domain.event.base import DomainEvent
from src.domain.values.event import DomainEventType


@dataclass(
    slots=True,
    kw_only=True,
)
class EventDeletedEvent(DomainEvent):
    deleted_event_id: UUID
    version: int = field(default=1, init=False)
    type: DomainEventType = field(
        default=DomainEventType("core.event_deleted"),
        init=False,
    )

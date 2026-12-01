from dataclasses import dataclass
from uuid import UUID

from src.domain.event.base import DomainEvent
from src.domain.values.event import DomainEventType


@dataclass(
    slots=True,
    kw_only=True,
)
class EventDeletedEvent(DomainEvent):
    deleted_event_id: UUID
    version = 1
    type = DomainEventType("core.event_deleted")

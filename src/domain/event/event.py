from dataclasses import dataclass
from uuid import UUID

from src.domain.event.base import DomainEvent


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class EventDeletedEvent(DomainEvent):
    deleted_event_id: UUID

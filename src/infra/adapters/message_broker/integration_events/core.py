from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class EventDeletedIntegrationEvent(BaseIntegrationEvent):
    source_context: Literal["Core"] = "Core"
    aggregate_type: Literal["Event"] = "Event"
    event_type: Literal["core.event_deleted"] = "core.event_deleted"
    deleted_event_id: UUID

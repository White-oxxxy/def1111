from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)


@dataclass
class Inbox(ABC):
    @abstractmethod
    async def add(self, event: BaseIntegrationEvent) -> None: ...

    @abstractmethod
    async def get_next_pending(self) -> BaseIntegrationEvent | None: ...

    @abstractmethod
    async def mark_as_processed(self, event_id: UUID) -> None: ...

    @abstractmethod
    async def mark_as_failed(self, event_id: UUID) -> None: ...

    @abstractmethod
    async def to_processed(self) -> list[BaseIntegrationEvent]: ...
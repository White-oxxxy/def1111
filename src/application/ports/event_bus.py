from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.event.base import DomainEvent


@dataclass
class EventBus(ABC):
    @abstractmethod
    async def publish(
        self, 
        event: DomainEvent,
    ) -> None: ...
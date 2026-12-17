from abc import ABC, abstractmethod

from src.application.ports.readers.activity_timeline.read_model import ActivityEvent


class ActivityTimelineProjectionWriter(ABC):
    @abstractmethod
    async def save(self, item: ActivityEvent, *, version: int) -> None: ...

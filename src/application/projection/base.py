from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from src.application.ports.readers.activity_timeline.projection_writer import (
    ActivityTimelineProjectionWriter,
)
from src.application.projection.activity import ActivityEventConvertor
from src.application.projection.exception import (
    IncompleteStreamException,
    InvalidProjectionNotificationException,
)
from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.base import DomainEvent


@dataclass(
    slots=True,
    kw_only=True,
)
class ProjectionHandler(ABC):
    event_type: ClassVar[type[ActivityDomainEvent]]
    _activity: ActivityTimelineProjectionWriter
    _activity_convertor: ActivityEventConvertor

    async def handle(
        self,
        events: list[DomainEvent],
        *,
        last_version: int = -1,
    ) -> None:
        if not events:
            raise IncompleteStreamException()

        if not all(isinstance(event, self.event_type) for event in events):
            raise InvalidProjectionNotificationException()

        if events[-1].aggregate_version.value <= last_version:
            return

        await self._write(events, last_version=last_version)
        for event in events:
            if (
                isinstance(event, ActivityDomainEvent)
                and event.aggregate_version.value > last_version
            ):
                await self._activity.save(
                    self._activity_convertor.from_event(event),
                    version=event.aggregate_version.value,
                )

    @abstractmethod
    async def _write(self, events: list[DomainEvent], *, last_version: int) -> None: ...

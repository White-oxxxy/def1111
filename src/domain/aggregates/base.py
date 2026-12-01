from abc import ABC
from copy import copy
from dataclasses import dataclass, field
from uuid import UUID

from src.domain.entities.base import TimestampEntity
from src.domain.event.base import DomainEvent
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.entity import EntityIdValue


@dataclass(
    slots=True,
    kw_only=True,
)
class Aggregate(
    TimestampEntity,
    ABC,
):
    _loaded_version: AggregateVersion = field(default=AggregateVersion(0))
    _version: AggregateVersion = field(default=AggregateVersion(0))
    _events: list[DomainEvent] = field(default_factory=list)

    def register_event(
        self, 
        event: DomainEvent,
    ) -> None:
        self._events.append(event)

    def pull_events(self) -> list[DomainEvent]:
        pulled_events: list[DomainEvent] = copy(self._events)

        self._events.clear()

        return pulled_events

    @classmethod
    def rehydrate(
        cls, 
        events: list[DomainEvent],
    ) -> Aggregate:
        aggregate: Aggregate = cls.__new__(cls)

        events.sort(key=lambda x: x.aggregate_version)
        aggregate._events = []

        for event in events:
            aggregate._when(event=event)

        event_with_max_version: DomainEvent = max(
            events, key=lambda e: e.aggregate_version,
        )
        max_version: int = event_with_max_version.aggregate_version.value

        aggregate._loaded_version = AggregateVersion(max_version)
        aggregate._version = AggregateVersion(max_version)

        return aggregate
        
    def _apply(
        self, 
        event: DomainEvent,
    ) -> None:
        event.aggregate_version = AggregateVersion(self._version.value)
        self.register_event(event=event)
        self._when(event)
        self._bump_version()
    
    def _when(
        self, 
        event: DomainEvent,
    ) -> None:
        ...
    
    def _set_id(
        self, 
        new_id: UUID,
    ) -> None:
        _id = EntityIdValue(new_id)
        self.id = _id
    
    def _set_version(
        self, 
        version: int,
    ) -> None:
        _version = AggregateVersion(version)
        self._version = _version
    
    def _bump_version(self) -> None:
        new_version = AggregateVersion(self._version.value + 1)
        self._version = new_version
    
    @property
    def loaded_version(self) -> AggregateVersion:
        return self._loaded_version
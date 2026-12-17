from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from src.domain.event.base import DomainEvent
from src.domain.event_store.exception import (
    EventNotRegisteredException,
    InvalidStreamKeyException,
)
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.entity import EntityIdValue


class DomainEventTypeMap:
    def __init__(self) -> None:
        self._map: dict[tuple[str, int], type[DomainEvent]] = {}

    def register(
        self,
        event_name: str,
        version: int,
        event_class: type[DomainEvent],
    ) -> None:
        key: tuple[str, int] = (event_name, version)

        self._map[key] = event_class

    def get(
        self,
        event_type: str,
        version: int,
    ) -> type[DomainEvent]:
        ev_type: type[DomainEvent] | None = self._map.get((event_type, version), None)

        if ev_type:
            return ev_type

        raise EventNotRegisteredException(
            event_name=event_type,
            version=version,
        )

    def __contains__(
        self,
        item: tuple[str, int],
    ) -> bool:
        return item in self._map

    def __repr__(self) -> str:
        return f"EventTypeMap({self._map})"


class AggregateType(StrEnum):
    MESSAGE = "Message"
    REACTIONS = "MessageReactions"
    VOICE = "MemberVoicePresence"
    STAGE = "StageInstance"


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class StreamKey:
    aggregate_type: AggregateType
    guild_id: str
    entity_id: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.aggregate_type, AggregateType)
            or not isinstance(self.guild_id, str)
            or not self.guild_id
            or not isinstance(self.entity_id, str)
            or not self.entity_id
        ):
            raise InvalidStreamKeyException()


class EventStore(ABC):
    @abstractmethod
    async def find_stream(self, key: StreamKey) -> EntityIdValue | None:
        raise NotImplementedError()

    @abstractmethod
    async def get_or_create_stream(self, key: StreamKey) -> EntityIdValue:
        raise NotImplementedError()

    @abstractmethod
    async def has_observation(
        self,
        aggregate_id: EntityIdValue,
        observation_id: UUID,
    ) -> bool:
        raise NotImplementedError()

    @abstractmethod
    async def save(
        self,
        events: list[DomainEvent],
        *,
        expected_version: AggregateVersion,
        observation_id: UUID | None = None,
    ) -> None:
        raise NotImplementedError()

    @abstractmethod
    async def load(
        self,
        aggregate_id: EntityIdValue,
        *,
        through_version: AggregateVersion | None = None,
    ) -> list[DomainEvent]:
        raise NotImplementedError()

    @abstractmethod
    async def get_current_agg_version(
        self,
        aggregate_id: EntityIdValue,
    ) -> AggregateVersion:
        raise NotImplementedError()

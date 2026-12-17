from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ProjectionKey:
    projection: str
    generation: int
    aggregate_id: UUID


class ProjectionOffsets(ABC):
    @abstractmethod
    async def get_for_update(self, key: ProjectionKey) -> int | None: ...

    @abstractmethod
    async def advance(self, key: ProjectionKey, version: int) -> None: ...

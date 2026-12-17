from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ProjectionOffsetDTO:
    projection: str
    generation: int
    aggregate_id: UUID
    last_version: int
    updated_at: datetime


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class InputProgressDTO:
    source_context: str
    partition_key: str
    consumer: str
    contiguous_position: int
    updated_at: datetime
    source_as_of: datetime | None = None

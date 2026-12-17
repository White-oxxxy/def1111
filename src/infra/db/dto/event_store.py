from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class AggregateStreamDTO:
    aggregate_id: UUID
    aggregate_type: str
    stream_key: tuple[str, str]
    current_version: int
    created_at: datetime
    updated_at: datetime

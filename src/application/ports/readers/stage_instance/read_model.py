from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class StageInstance:
    guild_id: str
    stage_instance_id: str
    aggregate_id: UUID
    channel_id: str
    topic: str | None = None
    discovered_at: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None

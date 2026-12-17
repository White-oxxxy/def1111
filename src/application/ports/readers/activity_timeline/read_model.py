from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ActivityParticipant:
    user_id: str
    role: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ActivityEvent:
    event_id: UUID
    guild_id: str
    event_type: str
    observed_at: datetime
    effective_at: datetime
    occurred_at: datetime | None = None
    channel_id: str | None = None
    message_id: str | None = None
    webhook_id: str | None = None
    participants: tuple[ActivityParticipant, ...]

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.domain.values.voice.base import VoiceFlagsValue


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class VoiceSession:
    start_event_id: UUID
    guild_id: str
    user_id: str
    channel_id: str
    start_at: datetime
    start_reason: str
    end_at: datetime | None = None
    end_event_id: UUID | None = None
    end_reason: str | None = None


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class VoiceStateSegment:
    session_start_event_id: UUID
    segment_event_id: UUID
    guild_id: str
    user_id: str
    channel_id: str
    start_at: datetime
    flags: VoiceFlagsValue
    end_at: datetime | None = None

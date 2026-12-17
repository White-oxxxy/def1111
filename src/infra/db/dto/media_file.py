from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaFileDTO:
    file_id: UUID
    guild_id: str
    object_key: str
    content_type: str
    status: str
    created_at: datetime
    size_bytes: int | None = None
    checksum: str | None = None
    deleted_at: datetime | None = None
    capture_id: UUID | None = None
    message_id: str | None = None
    source: str | None = None
    media_id: str | None = None
    attempts: int = 0
    next_attempt_at: datetime | None = None
    lease_until: datetime | None = None
    lease_token: UUID | None = None
    last_error_code: str | None = None

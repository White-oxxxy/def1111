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

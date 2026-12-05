from dataclasses import (
    dataclass,
    field,
)
from datetime import (
    UTC,
    datetime,
)
from enum import StrEnum
from typing import Any

from uuid_utils import (
    UUID,
    uuid7,
)


class MessageStatus(StrEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    PUBLISHED = "PUBLISHED"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class OutboxMessage:
    id: UUID = field(default_factory=uuid7)
    event_id: UUID
    event_type: str
    aggregate_id: str
    aggregate_type: str
    aggregate_version: int | None = None
    payload: dict[str, Any]
    source_context: str
    status: MessageStatus = field(default=MessageStatus.PENDING)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    published_at: datetime | None = None


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class InboxMessage:
    id: UUID = field(default_factory=uuid7)
    event_id: UUID
    event_type: str
    aggregate_id: str
    aggregate_type: str
    aggregate_version: int | None = None
    payload: dict[str, Any]
    source_context: str
    status: MessageStatus = field(default=MessageStatus.PENDING)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    processed_at: datetime | None = None
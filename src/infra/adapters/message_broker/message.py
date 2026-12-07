from typing import Any

from msgspec import (
    Struct,
    field,
)
from uuid_utils import (
    UUID,
    uuid7,
)


class Message(
    Struct,
    frozen=True,
    kw_only=True,
):
    id: UUID = field(default_factory=uuid7)
    body: bytes | Any
    partition: int | None = None
    timestamp_ms: int | None = None
    headers: dict[str, str] | None = None
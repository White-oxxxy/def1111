from dataclasses import dataclass

from src.application.ports.readers.query import PageQuery


@dataclass(frozen=True, slots=True, kw_only=True)
class ActivityTimelineQuery(PageQuery):
    user_id: str | None = None
    role: str | None = None
    event_type: str | None = None
    message_id: str | None = None

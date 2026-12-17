from dataclasses import dataclass

from src.application.ports.readers.query import PageQuery


@dataclass(frozen=True, slots=True, kw_only=True)
class VoiceActivityQuery(PageQuery):
    user_id: str | None = None

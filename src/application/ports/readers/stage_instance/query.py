from dataclasses import dataclass

from src.application.ports.readers.query import PageQuery


@dataclass(frozen=True, slots=True, kw_only=True)
class StageInstanceQuery(PageQuery):
    stage_instance_id: str | None = None

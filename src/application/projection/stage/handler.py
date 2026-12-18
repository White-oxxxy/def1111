from dataclasses import dataclass
from typing import override

from src.application.ports.readers.stage_instance.projection_writer import (
    StageInstanceProjectionWriter,
)
from src.application.projection.base import ProjectionHandler
from src.application.projection.stage.convertor import StageInstanceConvertor
from src.application.projection.stage.validator import StageProjectionValidator
from src.domain.aggregates.stage.base import StageInstanceAggregate
from src.domain.event.base import DomainEvent
from src.domain.event.stage import StageInstanceDomainEvent


@dataclass(
    slots=True,
    kw_only=True,
)
class StageProjectionHandler(ProjectionHandler):
    event_type = StageInstanceDomainEvent
    _stage: StageInstanceProjectionWriter
    _stage_convertor: StageInstanceConvertor
    _stage_validator: StageProjectionValidator

    @override
    async def _write(self, events: list[DomainEvent], *, last_version: int) -> None:
        stage = StageInstanceAggregate.rehydrate(events)
        latest = self._stage_validator.validate(stage, events[-1])
        await self._stage.save(
            self._stage_convertor.from_aggregate(latest, stage),
            version=stage.current_version.value,
        )

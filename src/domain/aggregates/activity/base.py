from dataclasses import dataclass
from typing import ClassVar

from src.domain.aggregates.activity.exception import (
    ActivitysEventsBelongToDifferentStreamsException,
)
from src.domain.aggregates.base import Aggregate
from src.domain.event.activity import ActivityDomainEvent
from src.domain.uuid7 import uuid7_native
from src.domain.values.entity import EntityIdValue


@dataclass(
    slots=True,
    kw_only=True,
)
class ActivityAggregate(Aggregate):
    stream_name: ClassVar[str]

    @staticmethod
    def new_stream_id() -> EntityIdValue:
        return EntityIdValue(uuid7_native())

    def _check_stream(self, event: ActivityDomainEvent) -> None:
        if event.aggregate_id != self.id:
            raise ActivitysEventsBelongToDifferentStreamsException

from dataclasses import dataclass
from typing import override

from src.application.ports.readers.voice_activity.projection_writer import (
    VoiceActivityProjectionWriter,
)
from src.application.ports.readers.voice_activity.read_model import VoiceSession
from src.application.projection.base import ProjectionHandler
from src.application.projection.voice.intervals import VoiceIntervalBuilder
from src.domain.aggregates.voice.base import VoiceAggregate
from src.domain.event.base import DomainEvent
from src.domain.event.voice import VoiceDomainEvent


@dataclass(
    slots=True,
    kw_only=True,
)
class VoiceProjectionHandler(ProjectionHandler):
    event_type = VoiceDomainEvent
    _voice: VoiceActivityProjectionWriter
    _intervals: VoiceIntervalBuilder

    @override
    async def _write(self, events: list[DomainEvent], *, last_version: int) -> None:
        aggregate = VoiceAggregate.rehydrate(events)
        version = aggregate.current_version.value

        for interval in self._intervals.from_events(events, last_version=last_version):
            if isinstance(interval, VoiceSession):
                await self._voice.save_session(
                    interval,
                    version=version,
                )
            else:
                await self._voice.save_segment(
                    interval,
                    version=version,
                )

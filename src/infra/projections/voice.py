from typing import override

from src.application.ports.readers.voice_activity.exception import (
    VoiceActivityException,
)
from src.application.ports.readers.voice_activity.projection_writer import (
    VoiceActivityProjectionWriter,
)
from src.application.ports.readers.voice_activity.read_model import (
    VoiceSession,
    VoiceStateSegment,
)
from src.infra.projections.base import ElasticsearchProjectionWriter
from src.infra.projections.indices import AnalyticsIndex


class ElasticsearchVoiceActivityProjectionWriter(
    ElasticsearchProjectionWriter, VoiceActivityProjectionWriter
):
    indices = (
        AnalyticsIndex.VOICE_SESSIONS,
        AnalyticsIndex.VOICE_SEGMENTS,
    )
    error = VoiceActivityException

    @override
    async def save_session(self, item: VoiceSession, *, version: int) -> None:
        await self._save(
            AnalyticsIndex.VOICE_SESSIONS,
            str(item.start_event_id),
            item,
            version,
        )

    @override
    async def save_segment(self, item: VoiceStateSegment, *, version: int) -> None:
        await self._save(
            AnalyticsIndex.VOICE_SEGMENTS,
            str(item.segment_event_id),
            item,
            version,
        )

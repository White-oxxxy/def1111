from typing import override

from src.application.ports.readers.read_model import Page
from src.application.ports.readers.voice_activity.exception import (
    VoiceActivityException,
)
from src.application.ports.readers.voice_activity.query import VoiceActivityQuery
from src.application.ports.readers.voice_activity.read_model import (
    VoiceSession,
    VoiceStateSegment,
)
from src.application.ports.readers.voice_activity.reader import VoiceActivityReader
from src.infra.projections.indices import AnalyticsIndex
from src.infra.readers.base import ElasticsearchPageReader
from src.infra.readers.filters import overlap, terms


class ElasticsearchVoiceActivityReader(ElasticsearchPageReader, VoiceActivityReader):
    @override
    async def read_sessions(self, query: VoiceActivityQuery) -> Page[VoiceSession]:
        return await self._page(
            query,
            AnalyticsIndex.VOICE_SESSIONS,
            VoiceSession,
            filters=[overlap(query.start, query.end), *terms(user_id=query.user_id)],
            timestamp="start_at",
            identity="start_event_id",
            error=VoiceActivityException,
        )

    @override
    async def read_segments(self, query: VoiceActivityQuery) -> Page[VoiceStateSegment]:
        return await self._page(
            query,
            AnalyticsIndex.VOICE_SEGMENTS,
            VoiceStateSegment,
            filters=[overlap(query.start, query.end), *terms(user_id=query.user_id)],
            timestamp="start_at",
            identity="segment_event_id",
            error=VoiceActivityException,
        )

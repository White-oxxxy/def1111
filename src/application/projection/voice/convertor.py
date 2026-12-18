from datetime import datetime
from operator import attrgetter
from uuid import UUID

from adaptix import P
from adaptix.conversion import allow_unlinked_optional, impl_converter, link

from src.application.ports.readers.voice_activity.read_model import (
    VoiceSession,
    VoiceStateSegment,
)
from src.domain.event.voice import (
    VoiceDomainEvent,
)
from src.domain.values.voice.base import VoiceFlagsValue


class VoiceIntervalConvertor:
    @staticmethod
    @impl_converter(
        recipe=[
            link(P.id, P.start_event_id),
            link(P.guild_discord_id, P.guild_id, coercer=attrgetter("value")),
            link(P.user_discord_id, P.user_id, coercer=attrgetter("value")),
            link(P.observed_at, P.start_at),
            link(P.type, P.start_reason, coercer=attrgetter("value")),
            allow_unlinked_optional(P.end_at | P.end_event_id | P.end_reason),
        ]
    )
    def to_session(event: VoiceDomainEvent, *, channel_id: str) -> VoiceSession: ...

    @staticmethod
    @impl_converter(
        recipe=[
            link(P.start_event_id, P.session_start_event_id),
        ]
    )
    def to_segment(
        session: VoiceSession,
        *,
        segment_event_id: UUID,
        start_at: datetime,
        flags: VoiceFlagsValue,
    ) -> VoiceStateSegment: ...

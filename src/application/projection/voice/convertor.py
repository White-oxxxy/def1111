from collections.abc import Iterator, Sequence
from dataclasses import replace

from src.application.ports.readers.voice_activity.read_model import (
    VoiceSession,
    VoiceStateSegment,
)
from src.application.projection.voice.exception import VoiceProjectionException
from src.domain.event.base import DomainEvent
from src.domain.event.voice import (
    ConnectedVoiceStateRecordedDomainEvent,
    VoiceDomainEvent,
    VoiceFlagsChangedDomainEvent,
    VoiceStateRecordedDomainEvent,
)


class VoiceIntervalConvertor:
    @staticmethod
    def from_events(
        events: Sequence[DomainEvent],
        *,
        last_version: int,
    ) -> Iterator[VoiceSession | VoiceStateSegment]:
        session = None
        segment = None
        session_version = segment_version = -1

        for event in events:
            if not isinstance(event, VoiceDomainEvent):
                raise VoiceProjectionException()

            version = event.aggregate_version.value
            flags_changed = isinstance(event, VoiceFlagsChangedDomainEvent)

            if segment is not None:
                if event.observed_at < segment.start_at:
                    raise VoiceProjectionException()

                if version > last_version:
                    yield replace(segment, end_at=event.observed_at)

                segment = None

            if session is not None and not flags_changed:
                if version > last_version:
                    yield replace(
                        session,
                        end_at=event.observed_at,
                        end_event_id=event.id,
                        end_reason=event.type.value,
                    )

                session = None

            if (
                not isinstance(
                    event,
                    (
                        VoiceStateRecordedDomainEvent,
                        ConnectedVoiceStateRecordedDomainEvent,
                    ),
                )
                or event.channel_discord_id is None
            ):
                continue

            if not flags_changed:
                session_version = version
                session = VoiceSession(
                    start_event_id=event.id,
                    guild_id=event.guild_discord_id.value,
                    user_id=event.user_discord_id.value,
                    channel_id=event.channel_discord_id.value,
                    start_at=event.observed_at,
                    start_reason=event.type.value,
                )

            if session is None or session.channel_id != event.channel_discord_id.value:
                raise VoiceProjectionException()

            segment_version = version
            segment = VoiceStateSegment(
                session_start_event_id=session.start_event_id,
                segment_event_id=event.id,
                guild_id=session.guild_id,
                channel_id=session.channel_id,
                user_id=session.user_id,
                start_at=event.observed_at,
                flags=event.voice_flags,
            )

        if session is not None and session_version > last_version:
            yield session

        if segment is not None and segment_version > last_version:
            yield segment

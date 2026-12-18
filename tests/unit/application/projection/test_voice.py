from datetime import timedelta

import pytest

from src.application.ports.readers.voice_activity.read_model import (
    VoiceSession,
    VoiceStateSegment,
)
from src.application.projection.voice.convertor import VoiceIntervalConvertor
from src.application.projection.voice.exception import VoiceProjectionException
from src.application.projection.voice.intervals import VoiceIntervalBuilder
from src.domain.event.voice import (
    VoiceChannelJoinedDomainEvent,
    VoiceChannelObservationInterruptedDomainEvent,
    VoiceFlagsChangedDomainEvent,
    VoicePresenceReconciledDomainEvent,
)
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.voice.base import VoiceFlagsValue
from tests.factories.events import make_event


def test_flags_and_gap() -> None:
    joined = make_event(VoiceChannelJoinedDomainEvent)
    muted = make_event(VoiceFlagsChangedDomainEvent)
    interrupted = make_event(VoiceChannelObservationInterruptedDomainEvent)
    reconciled = make_event(VoicePresenceReconciledDomainEvent)
    events = [joined, muted, interrupted, reconciled]
    joined.voice_flags = VoiceFlagsValue()
    interrupted.previous_channel_discord_id = joined.channel_discord_id

    for index, event in enumerate(events):
        event.aggregate_id = joined.aggregate_id
        event.aggregate_version = AggregateVersion(index + 1)
        event.observed_at = joined.observed_at + timedelta(minutes=index)

    builder = VoiceIntervalBuilder(_convertor=VoiceIntervalConvertor())
    intervals = list(builder.from_events(events, last_version=-1))
    first, second = [item for item in intervals if isinstance(item, VoiceSession)]
    initial, changed, resumed = [
        item for item in intervals if isinstance(item, VoiceStateSegment)
    ]
    assert initial.end_at == changed.start_at == muted.observed_at
    assert not initial.flags.muted and changed.flags.muted
    assert first.end_at == changed.end_at == interrupted.observed_at
    assert second.start_at == resumed.start_at == reconciled.observed_at
    assert first.end_at is not None and first.end_at < second.start_at
    assert second.end_at is resumed.end_at is None
    assert list(builder.from_events(events, last_version=3)) == [
        second,
        resumed,
    ]


def test_interval_rejects_reversed_time_and_orphan_flags() -> None:
    joined = make_event(VoiceChannelJoinedDomainEvent)
    changed = make_event(VoiceFlagsChangedDomainEvent)
    changed.observed_at = joined.observed_at - timedelta(seconds=1)
    builder = VoiceIntervalBuilder(_convertor=VoiceIntervalConvertor())
    with pytest.raises(VoiceProjectionException):
        list(builder.from_events([joined, changed], last_version=-1))
    with pytest.raises(VoiceProjectionException):
        list(builder.from_events([changed], last_version=-1))

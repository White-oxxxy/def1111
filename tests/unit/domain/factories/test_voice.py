from datetime import UTC, datetime, timedelta

import pytest

from src.domain.aggregates.voice.base import VoiceAggregate
from src.domain.aggregates.voice.exception import ConnectedVoiceFlagsRequiredException
from src.domain.event.voice import (
    VoiceChannelJoinedDomainEvent,
    VoiceChannelLeftDomainEvent,
    VoiceChannelMovedDomainEvent,
    VoiceFlagsChangedDomainEvent,
    VoicePresenceDiscoveredDomainEvent,
    VoicePresenceReconciledDomainEvent,
)
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.voice.base import VoiceFlagsValue


def test_first_snapshot_and_reconciliation_are_distinct() -> None:
    voice = VoiceAggregate(id=VoiceAggregate.new_stream_id())
    guild = GuildDiscordIdValue("11")
    user = UserDiscordIdValue("22")
    channel = ChannelDiscordIdValue("33")
    now = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ConnectedVoiceFlagsRequiredException):
        voice.observe(
            guild_discord_id=guild,
            user_discord_id=user,
            channel_discord_id=channel,
            observed_at=now,
        )
    for _ in range(2):
        voice.observe(
            guild_discord_id=guild,
            user_discord_id=user,
            channel_discord_id=channel,
            observed_at=now,
            flags=VoiceFlagsValue(),
            snapshot=True,
        )
    (discovery,) = voice.pull_events()
    assert isinstance(discovery, VoicePresenceDiscoveredDomainEvent)
    voice.interrupt(guild, user, now)
    voice.observe(
        guild_discord_id=guild,
        user_discord_id=user,
        channel_discord_id=None,
        observed_at=now,
        snapshot=True,
    )
    gap, resumed = voice.pull_events()
    assert isinstance(resumed, VoicePresenceReconciledDomainEvent)
    replayed = VoiceAggregate.rehydrate([discovery, gap, resumed])
    assert not replayed.interrupted and replayed.channel_discord_id is None
    assert replayed.pull_events() == []


def test_live_transitions_and_duplicate_disconnect() -> None:
    voice = VoiceAggregate(id=VoiceAggregate.new_stream_id())
    first = ChannelDiscordIdValue("1")
    second = ChannelDiscordIdValue("2")
    flags = VoiceFlagsValue(muted=True)
    states = [
        (first, VoiceFlagsValue()),
        (first, flags),
        (second, flags),
        (None, None),
        (None, None),
    ]
    for offset, (channel, state) in enumerate(states):
        voice.observe(
            guild_discord_id=GuildDiscordIdValue("11"),
            user_discord_id=UserDiscordIdValue("22"),
            observed_at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=offset),
            channel_discord_id=channel,
            flags=state,
        )
    joined, changed, moved, left = voice.pull_events()
    assert isinstance(joined, VoiceChannelJoinedDomainEvent)
    assert isinstance(changed, VoiceFlagsChangedDomainEvent)
    assert isinstance(moved, VoiceChannelMovedDomainEvent)
    assert (moved.previous_channel_discord_id, moved.channel_discord_id) == (
        first,
        second,
    )
    assert moved.voice_flags == flags
    assert isinstance(left, VoiceChannelLeftDomainEvent)
    assert left.previous_channel_discord_id == second
    assert voice.channel_discord_id is None and not voice.interrupted

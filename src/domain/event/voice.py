from dataclasses import dataclass, field

from src.domain.event.activity import ActivityDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.voice.base import VoiceFlagsValue


@dataclass(
    kw_only=True,
    slots=True,
)
class VoiceDomainEvent(ActivityDomainEvent):
    user_discord_id: UserDiscordIdValue


@dataclass(
    kw_only=True,
    slots=True,
)
class VoiceStateRecordedDomainEvent(VoiceDomainEvent):
    channel_discord_id: ChannelDiscordIdValue | None
    voice_flags: VoiceFlagsValue = field(default_factory=VoiceFlagsValue)


@dataclass(
    kw_only=True,
    slots=True,
)
class VoicePresenceDiscoveredDomainEvent(VoiceStateRecordedDomainEvent):
    event_name = "analytics.voice.presence_discovered"


@dataclass(
    kw_only=True,
    slots=True,
)
class VoicePresenceReconciledDomainEvent(VoiceStateRecordedDomainEvent):
    event_name = "analytics.voice.presence_reconciled"


@dataclass(
    kw_only=True,
    slots=True,
)
class ConnectedVoiceStateRecordedDomainEvent(VoiceDomainEvent):
    channel_discord_id: ChannelDiscordIdValue
    voice_flags: VoiceFlagsValue = field(default_factory=VoiceFlagsValue)


@dataclass(
    kw_only=True,
    slots=True,
)
class VoiceChannelJoinedDomainEvent(ConnectedVoiceStateRecordedDomainEvent):
    event_name = "analytics.voice.channel_joined"


@dataclass(
    kw_only=True,
    slots=True,
)
class VoiceChannelMovedDomainEvent(ConnectedVoiceStateRecordedDomainEvent):
    event_name = "analytics.voice.channel_moved"
    previous_channel_discord_id: ChannelDiscordIdValue


@dataclass(
    kw_only=True,
    slots=True,
)
class VoiceFlagsChangedDomainEvent(ConnectedVoiceStateRecordedDomainEvent):
    event_name = "analytics.voice.flags_changed"


@dataclass(
    kw_only=True,
    slots=True,
)
class VoiceChannelLeftDomainEvent(VoiceDomainEvent):
    event_name = "analytics.voice.channel_left"
    previous_channel_discord_id: ChannelDiscordIdValue


@dataclass(
    kw_only=True,
    slots=True,
)
class VoiceChannelObservationInterruptedDomainEvent(VoiceDomainEvent):
    event_name = "analytics.voice.channel_observation_interrupted"
    previous_channel_discord_id: ChannelDiscordIdValue

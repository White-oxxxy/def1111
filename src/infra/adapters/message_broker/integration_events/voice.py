from dataclasses import dataclass
from typing import Literal

from src.infra.adapters.message_broker.integration_events.activity import (
    ActivityIntegrationEvent,
)


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoiceFlags:
    muted: bool
    deafened: bool
    self_muted: bool
    self_deafened: bool
    suppressed: bool


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoiceIntegrationEvent(ActivityIntegrationEvent):
    aggregate_type: Literal["MemberVoicePresence"] = "MemberVoicePresence"
    user_discord_id: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoiceStateRecordedIntegrationEvent(VoiceIntegrationEvent):
    channel_discord_id: str | None
    voice_flags: VoiceFlags


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoicePresenceDiscoveredIntegrationEvent(VoiceStateRecordedIntegrationEvent):
    event_type: Literal["analytics.voice.presence_discovered"] = (
        "analytics.voice.presence_discovered"
    )


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoicePresenceReconciledIntegrationEvent(VoiceStateRecordedIntegrationEvent):
    event_type: Literal["analytics.voice.presence_reconciled"] = (
        "analytics.voice.presence_reconciled"
    )


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class ConnectedVoiceStateRecordedIntegrationEvent(VoiceIntegrationEvent):
    channel_discord_id: str
    voice_flags: VoiceFlags


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoiceChannelJoinedIntegrationEvent(ConnectedVoiceStateRecordedIntegrationEvent):
    event_type: Literal["analytics.voice.channel_joined"] = (
        "analytics.voice.channel_joined"
    )


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoiceChannelMovedIntegrationEvent(ConnectedVoiceStateRecordedIntegrationEvent):
    event_type: Literal["analytics.voice.channel_moved"] = (
        "analytics.voice.channel_moved"
    )
    previous_channel_discord_id: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoiceFlagsChangedIntegrationEvent(ConnectedVoiceStateRecordedIntegrationEvent):
    event_type: Literal["analytics.voice.flags_changed"] = (
        "analytics.voice.flags_changed"
    )


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoiceChannelLeftIntegrationEvent(VoiceIntegrationEvent):
    event_type: Literal["analytics.voice.channel_left"] = "analytics.voice.channel_left"
    previous_channel_discord_id: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class VoiceChannelObservationInterruptedIntegrationEvent(VoiceIntegrationEvent):
    event_type: Literal["analytics.voice.channel_observation_interrupted"] = (
        "analytics.voice.channel_observation_interrupted"
    )
    previous_channel_discord_id: str

from dataclasses import dataclass
from typing import Literal

from src.infra.adapters.message_broker.integration_events.discord import (
    DiscordObservation,
)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObservedVoiceFlags:
    muted: bool
    deafened: bool
    self_muted: bool
    self_deafened: bool
    suppressed: bool


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class VoiceObservation(DiscordObservation):
    user_id: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class VoiceStateObservedIntegrationEvent(VoiceObservation):
    event_type: Literal["voice.state_observed"] = "voice.state_observed"
    source: Literal["gateway", "reconciliation"]
    connected: bool
    channel_id: str | None = None
    flags: ObservedVoiceFlags | None = None


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class VoiceObservationInterruptedIntegrationEvent(VoiceObservation):
    event_type: Literal["voice.observation_interrupted"] = (
        "voice.observation_interrupted"
    )
    source: Literal["gateway"]

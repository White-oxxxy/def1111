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
class StageObservation(DiscordObservation):
    channel_id: str
    stage_instance_id: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class StageInstanceObservedIntegrationEvent(StageObservation):
    event_type: Literal["stage.instance_observed"] = "stage.instance_observed"
    source: Literal["gateway", "reconciliation"]
    topic: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class StageUpdateObservedIntegrationEvent(StageObservation):
    event_type: Literal["stage.updated"] = "stage.updated"
    source: Literal["gateway"]
    topic: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class StageDeletionObservedIntegrationEvent(StageObservation):
    event_type: Literal["stage.deleted"] = "stage.deleted"
    source: Literal["gateway"]

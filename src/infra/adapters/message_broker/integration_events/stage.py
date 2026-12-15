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
class StageInstanceIntegrationEvent(ActivityIntegrationEvent):
    aggregate_type: Literal["StageInstance"] = "StageInstance"
    stage_instance_discord_id: str
    channel_discord_id: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class StageInstanceDiscoveredIntegrationEvent(StageInstanceIntegrationEvent):
    event_type: Literal["analytics.stage.instance_discovered"] = (
        "analytics.stage.instance_discovered"
    )
    topic: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class StageInstanceStartedIntegrationEvent(StageInstanceIntegrationEvent):
    event_type: Literal["analytics.stage.instance_started"] = (
        "analytics.stage.instance_started"
    )
    topic: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class StageTopicChangedIntegrationEvent(StageInstanceIntegrationEvent):
    event_type: Literal["analytics.stage.topic_changed"] = (
        "analytics.stage.topic_changed"
    )
    topic: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class StageInstanceEndedIntegrationEvent(StageInstanceIntegrationEvent):
    event_type: Literal["analytics.stage.instance_ended"] = (
        "analytics.stage.instance_ended"
    )

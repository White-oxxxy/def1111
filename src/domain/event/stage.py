from dataclasses import dataclass

from src.domain.event.activity import ActivityDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.stage.base import (
    StageInstanceDiscordIdValue,
    StageInstanceTopicNameValue,
)


@dataclass(
    kw_only=True, 
    slots=True,
)
class StageInstanceDomainEvent(ActivityDomainEvent):
    stage_instance_discord_id: StageInstanceDiscordIdValue
    channel_discord_id: ChannelDiscordIdValue


@dataclass(
    kw_only=True, 
    slots=True,
)
class StageInstanceDiscoveredDomainEvent(StageInstanceDomainEvent):
    event_name = "analytics.stage.instance_discovered"
    topic: StageInstanceTopicNameValue


@dataclass(
    kw_only=True, 
    slots=True,
)
class StageInstanceStartedDomainEvent(StageInstanceDomainEvent):
    event_name = "analytics.stage.instance_started"
    topic: StageInstanceTopicNameValue


@dataclass(
    kw_only=True, 
    slots=True,
)
class StageTopicChangedDomainEvent(StageInstanceDomainEvent):
    event_name = "analytics.stage.topic_changed"
    topic: StageInstanceTopicNameValue


@dataclass(
    kw_only=True, 
    slots=True,
)
class StageInstanceEndedDomainEvent(StageInstanceDomainEvent):
    event_name = "analytics.stage.instance_ended"
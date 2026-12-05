from dataclasses import dataclass, field
from datetime import datetime

from src.domain.aggregates.activity.base import ActivityAggregate
from src.domain.aggregates.stage.exception import (
    EventTypeIsntBelongToStageInstanceException,
    StageBelongsToDifferentDiscordInstanceException,
    UnsupportedStageInstanceEventException,
)
from src.domain.event.base import DomainEvent
from src.domain.event.stage import (
    StageInstanceDiscoveredDomainEvent,
    StageInstanceDomainEvent,
    StageInstanceEndedDomainEvent,
    StageInstanceStartedDomainEvent,
    StageTopicChangedDomainEvent,
)
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.stage.base import (
    StageInstanceDiscordIdValue,
    StageInstanceTopicNameValue,
)


@dataclass(kw_only=True, slots=True)
class StageInstanceAggregate(ActivityAggregate):
    stream_name = "stage-instance"

    guild_discord_id: GuildDiscordIdValue | None = field(
        default=None, 
        init=False,
    )
    stage_instance_discord_id: StageInstanceDiscordIdValue | None = field(
        default=None,
        init=False,
    )
    channel_discord_id: ChannelDiscordIdValue | None = field(
        default=None, 
        init=False,
    )
    topic: StageInstanceTopicNameValue | None = field(
        default=None, 
        init=False,
    )
    discovered_at: datetime | None = field(
        default=None, 
        init=False,
    )
    started_at: datetime | None = field(
        default=None, 
        init=False,
    )
    ended_at: datetime | None = field(
        default=None, 
        init=False,
    )

    def observe(
        self, 
        event: StageInstanceDomainEvent,
    ) -> None:
        self._validate_event(event)

        match event:
            case StageInstanceDiscoveredDomainEvent():
                if (
                    self.discovered_at is not None
                    or self.started_at is not None
                    or self.ended_at is not None
                ):
                    return

            case StageInstanceStartedDomainEvent():
                if self.started_at is not None:
                    return
            
                if self.ended_at is not None and (
                    event.occurred_at is None 
                    or event.occurred_at > self.ended_at
                ):
                    return

            case StageTopicChangedDomainEvent():
                if (
                    self.ended_at is not None
                    or self.topic == event.topic
                ):
                    return

            case StageInstanceEndedDomainEvent():
                if self.ended_at is not None:
                    return

        self._apply(event)

    def _validate_event(
        self, 
        event: StageInstanceDomainEvent,
    ) -> None:
        self._check_stream(event)

        if self.guild_discord_id is not None and (
            self.guild_discord_id != event.guild_discord_id
            or self.stage_instance_discord_id != event.stage_instance_discord_id
            or self.channel_discord_id != event.channel_discord_id
        ):
            raise StageBelongsToDifferentDiscordInstanceException()

    def _when(self, event: DomainEvent) -> None:
        if not isinstance(event, StageInstanceDomainEvent):
            raise EventTypeIsntBelongToStageInstanceException()

        self._validate_event(event)

        match event:
            case StageInstanceDiscoveredDomainEvent():
                self.discovered_at = event.observed_at
                if self.topic is None:
                    self.topic = event.topic

            case StageInstanceStartedDomainEvent():
                self.started_at = event.effective_at
                if self.topic is None:
                    self.topic = event.topic

            case StageTopicChangedDomainEvent():
                self.topic = event.topic

            case StageInstanceEndedDomainEvent():
                ended_at = event.effective_at
            
                if (
                    self.started_at is not None
                    and self.started_at > ended_at
                ):
                    self.started_at = None
                
                self.ended_at = ended_at

            case _:
                raise UnsupportedStageInstanceEventException(event=event)

        self.guild_discord_id = event.guild_discord_id
        self.stage_instance_discord_id = event.stage_instance_discord_id
        self.channel_discord_id = event.channel_discord_id
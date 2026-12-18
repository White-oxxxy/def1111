from dataclasses import (
    dataclass,
    field,
)
from datetime import datetime
from typing import ClassVar

from src.domain.event.base import DomainEvent
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.event import DomainEventType
from src.domain.values.guild import GuildDiscordIdValue


@dataclass(
    kw_only=True,
    slots=True,
)
class ActivityDomainEvent(DomainEvent):
    event_name: ClassVar[str]

    guild_discord_id: GuildDiscordIdValue
    observed_at: datetime
    occurred_at: datetime | None = None
    aggregate_version: AggregateVersion = field(
        default_factory=AggregateVersion.initial
    )

    def __post_init__(self) -> None:
        self.type = DomainEventType(self.event_name)
        self.version = 1

    @property
    def effective_at(self) -> datetime:
        return self.occurred_at or self.observed_at

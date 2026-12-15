from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class ActivityIntegrationEvent(BaseIntegrationEvent):
    source_context: Literal["Analytics"] = "Analytics"
    guild_discord_id: str
    observed_at: datetime
    occurred_at: datetime | None = None

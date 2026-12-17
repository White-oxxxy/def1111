from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MediaCaptureIntegrationEvent(BaseIntegrationEvent):
    aggregate_type: Literal["MediaCapture"] = "MediaCapture"
    capture_id: UUID
    guild_id: str
    message_id: str
    source: str
    media_id: str
    size_bytes: int
    checksum: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MediaStagedIntegrationEvent(MediaCaptureIntegrationEvent):
    source_context: Literal["Collector"] = "Collector"
    event_type: Literal["media.staged"] = "media.staged"
    observation_id: UUID
    content_type: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MediaStoredIntegrationEvent(MediaCaptureIntegrationEvent):
    source_context: Literal["Analytics"] = "Analytics"
    event_type: Literal["media.stored"] = "media.stored"

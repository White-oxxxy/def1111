from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from src.infra.adapters.message_broker.integration_events.discord import (
    DiscordObservation,
)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObservedMedia:
    media_id: str
    kind: Literal["image", "gif", "sticker"]
    source: Literal["attachment", "sticker"]
    filename: str | None = None
    content_type: str | None = None


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObservedContent:
    text: str | None = field(default=None, repr=False)
    media: tuple[ObservedMedia, ...] | None = None


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageObservation(DiscordObservation):
    channel_id: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageObservedIntegrationEvent(MessageObservation):
    event_type: Literal["message.observed"] = "message.observed"
    source: Literal["gateway", "history"]
    message_id: str
    message_type: int
    sent_at: datetime
    edited_at: datetime | None = None
    author_id: str | None = None
    author_is_bot: bool | None = None
    webhook_id: str | None = None
    content: ObservedContent | None = field(default=None, repr=False)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageUpdateObservedIntegrationEvent(MessageObservation):
    event_type: Literal["message.updated"] = "message.updated"
    source: Literal["gateway"]
    message_id: str
    edited_at: datetime | None = None
    author_id: str | None = None
    content: ObservedContent | None = field(default=None, repr=False)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageDeletionObservedIntegrationEvent(MessageObservation):
    event_type: Literal["message.deleted"] = "message.deleted"
    source: Literal["gateway"]
    message_id: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessagesBulkDeletionObservedIntegrationEvent(MessageObservation):
    event_type: Literal["messages.bulk_deleted"] = "messages.bulk_deleted"
    source: Literal["gateway"]
    message_ids: tuple[str, ...]

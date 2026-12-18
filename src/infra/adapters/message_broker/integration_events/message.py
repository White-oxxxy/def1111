from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from src.infra.adapters.message_broker.integration_events.activity import (
    ActivityIntegrationEvent,
)


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MessageMedia:
    media_discord_id: str
    kind: Literal["image", "gif", "sticker"]
    source: Literal["attachment", "link", "sticker"]
    url: str | None = None
    filename: str | None = None
    content_type: str | None = None


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MessageContent:
    text: str | None = None
    media: tuple[MessageMedia, ...] | None = None


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MessageIntegrationEvent(ActivityIntegrationEvent):
    aggregate_type: Literal["Message"] = "Message"
    message_discord_id: str
    channel_discord_id: str


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MessageOriginRecordedIntegrationEvent(MessageIntegrationEvent):
    sent_at: datetime
    edited_at: datetime | None = None
    content: MessageContent | None = None
    author_discord_id: str | None = None
    webhook_discord_id: str | None = None
    message_type: int | None = None
    author_is_bot: bool | None = None


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MessageCreatedIntegrationEvent(MessageOriginRecordedIntegrationEvent):
    event_type: Literal["analytics.message.created"] = "analytics.message.created"


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MessageDiscoveredInHistoryIntegrationEvent(MessageOriginRecordedIntegrationEvent):
    event_type: Literal["analytics.message.discovered_in_history"] = (
        "analytics.message.discovered_in_history"
    )


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MessageEditedIntegrationEvent(MessageIntegrationEvent):
    event_type: Literal["analytics.message.edited"] = "analytics.message.edited"
    content: MessageContent | None = None
    author_discord_id: str | None = None


@dataclass(
    frozen=True,
    kw_only=True,
    slots=True,
)
class MessageDeletedIntegrationEvent(MessageIntegrationEvent):
    event_type: Literal["analytics.message.deleted"] = "analytics.message.deleted"
    author_discord_id: str | None = None

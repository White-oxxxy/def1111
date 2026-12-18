from dataclasses import dataclass
from datetime import datetime

from src.domain.event.activity import ActivityDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.message.base import (
    MessageContentValue,
    MessageDiscordIdValue,
)
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.webhook import WebhookDiscordIdValue


@dataclass(
    kw_only=True,
    slots=True,
)
class MessageDomainEvent(ActivityDomainEvent):
    message_discord_id: MessageDiscordIdValue
    channel_discord_id: ChannelDiscordIdValue


@dataclass(
    kw_only=True,
    slots=True,
)
class MessageOriginRecordedDomainEvent(MessageDomainEvent):
    sent_at: datetime
    edited_at: datetime | None = None
    content: MessageContentValue | None = None
    author_discord_id: UserDiscordIdValue | None = None
    webhook_discord_id: WebhookDiscordIdValue | None = None
    message_type: int | None = None
    author_is_bot: bool | None = None


@dataclass(
    kw_only=True,
    slots=True,
)
class MessageCreatedDomainEvent(MessageOriginRecordedDomainEvent):
    event_name = "analytics.message.created"


@dataclass(
    kw_only=True,
    slots=True,
)
class MessageDiscoveredInHistoryDomainEvent(MessageOriginRecordedDomainEvent):
    event_name = "analytics.message.discovered_in_history"


@dataclass(
    kw_only=True,
    slots=True,
)
class MessageEditedDomainEvent(MessageDomainEvent):
    event_name = "analytics.message.edited"
    content: MessageContentValue | None = None
    author_discord_id: UserDiscordIdValue | None = None


@dataclass(
    kw_only=True,
    slots=True,
)
class MessageDeletedDomainEvent(MessageDomainEvent):
    event_name = "analytics.message.deleted"
    author_discord_id: UserDiscordIdValue | None = None

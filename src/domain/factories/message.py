from datetime import datetime

from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDiscoveredInHistoryDomainEvent,
    MessageOriginRecordedDomainEvent,
)
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.entity import EntityIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageContentValue, MessageDiscordIdValue
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.webhook import WebhookDiscordIdValue


class MessageEventFactory:
    @staticmethod
    def origin(
        *,
        aggregate_id: EntityIdValue,
        guild_id: str,
        channel_id: str,
        message_id: str,
        sent_at: datetime,
        observed_at: datetime,
        from_history: bool,
        occurred_at: datetime | None = None,
        edited_at: datetime | None = None,
        author_id: str | None = None,
        webhook_id: str | None = None,
        content: MessageContentValue | None = None,
        message_type: int | None = None,
        author_is_bot: bool | None = None,
    ) -> MessageOriginRecordedDomainEvent:
        event_type = (
            MessageDiscoveredInHistoryDomainEvent
            if from_history
            else MessageCreatedDomainEvent
        )
        return event_type(
            aggregate_id=aggregate_id,
            guild_discord_id=GuildDiscordIdValue(guild_id),
            channel_discord_id=ChannelDiscordIdValue(channel_id),
            message_discord_id=MessageDiscordIdValue(message_id),
            author_discord_id=UserDiscordIdValue(author_id)
            if author_id is not None
            else None,
            webhook_discord_id=WebhookDiscordIdValue(webhook_id)
            if webhook_id is not None
            else None,
            content=content,
            message_type=message_type,
            author_is_bot=author_is_bot,
            observed_at=observed_at,
            occurred_at=occurred_at,
            sent_at=sent_at,
            edited_at=edited_at,
        )

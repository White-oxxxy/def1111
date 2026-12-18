from dataclasses import dataclass
from datetime import datetime
from typing import override

from src.domain.aggregates.activity.base import ActivityAggregate
from src.domain.aggregates.message.exception import (
    EventTypeIsntBelongToMessageException,
    UnsupportedMessageEventException,
)
from src.domain.event.base import DomainEvent
from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDeletedDomainEvent,
    MessageDiscoveredInHistoryDomainEvent,
    MessageDomainEvent,
    MessageEditedDomainEvent,
    MessageOriginRecordedDomainEvent,
)
from src.domain.policies.message import MessageContentUpdatePolicy
from src.domain.validators.message import MessageObservationValidator
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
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
class MessageAggregate(ActivityAggregate):
    stream_name = "message"

    message_discord_id: MessageDiscordIdValue | None = None
    guild_discord_id: GuildDiscordIdValue | None = None
    channel_discord_id: ChannelDiscordIdValue | None = None
    author_discord_id: UserDiscordIdValue | None = None
    webhook_discord_id: WebhookDiscordIdValue | None = None
    message_type: int | None = None
    author_is_bot: bool | None = None
    content: MessageContentValue | None = None
    deleted_at: datetime | None = None
    text_updated_at: datetime | None = None
    media_updated_at: datetime | None = None
    sent_at: datetime | None = None

    def observe(self, event: MessageDomainEvent) -> None:
        MessageObservationValidator.validate(self, event)

        if (
            isinstance(event, MessageOriginRecordedDomainEvent)
            and self.sent_at is not None
        ):
            content_at = event.edited_at or event.sent_at

            fills_author = (
                self.author_discord_id is None and event.author_discord_id is not None
            )
            fills_webhook = (
                self.webhook_discord_id is None and event.webhook_discord_id is not None
            )
            updates_content = MessageContentUpdatePolicy.select(
                self,
                event.content,
                content_at,
            )

            fills_type = self.message_type is None and event.message_type is not None
            fills_bot = self.author_is_bot is None and event.author_is_bot is not None

            if not (
                fills_author
                or fills_webhook
                or fills_type
                or fills_bot
                or updates_content is not None
            ):
                return

        if isinstance(event, MessageDeletedDomainEvent) and self.deleted_at is not None:
            return

        self._apply(event)

    def _update_content(
        self,
        content: MessageContentValue | None,
        content_at: datetime,
    ) -> None:
        if content is None:
            return
        update = MessageContentUpdatePolicy.select(self, content, content_at)
        if update is None:
            return

        current = self.content
        text = current.text if current is not None else None
        media = current.media if current is not None else None

        if update.text:
            text = content.text
            self.text_updated_at = content_at

        if update.media:
            media = content.media
            self.media_updated_at = content_at

        self.content = MessageContentValue(text=text, media=media)

    @override
    def _when(self, event: DomainEvent) -> None:
        if not isinstance(event, MessageDomainEvent):
            raise EventTypeIsntBelongToMessageException()

        MessageObservationValidator.validate(self, event)

        match event:
            case MessageCreatedDomainEvent() | MessageDiscoveredInHistoryDomainEvent():
                if self.message_type is None:
                    self.message_type = event.message_type

                if self.author_is_bot is None:
                    self.author_is_bot = event.author_is_bot

                if self.sent_at is None:
                    self.sent_at = event.sent_at

                if self.author_discord_id is None:
                    self.author_discord_id = event.author_discord_id

                if self.webhook_discord_id is None:
                    self.webhook_discord_id = event.webhook_discord_id

                self._update_content(
                    event.content,
                    event.edited_at or event.sent_at,
                )

            case MessageEditedDomainEvent():
                if (
                    self.author_discord_id is None
                    and event.author_discord_id is not None
                ):
                    self.author_discord_id = event.author_discord_id

                self._update_content(event.content, event.effective_at)

            case MessageDeletedDomainEvent():
                self.deleted_at = event.effective_at
                self.content = None
                self.text_updated_at = None
                self.media_updated_at = None

            case _:
                raise UnsupportedMessageEventException(event=event)

        self.channel_discord_id = event.channel_discord_id
        self.message_discord_id = event.message_discord_id
        self.guild_discord_id = event.guild_discord_id

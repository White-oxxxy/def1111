from dataclasses import dataclass
from datetime import datetime

from src.domain.aggregates.activity.base import ActivityAggregate
from src.domain.aggregates.message.exception import (
    DifferentMessagesChannelIdException,
    DifferentMessagesEventsException,
    DifferentMessagesGuildIdException,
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
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import (
    MessageContentValue,
    MessageDiscordIdValue,
    MessageTextValue,
)
from src.domain.values.message.media import MessageMediaValue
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
    content: MessageContentValue | None = None
    deleted_at: datetime | None = None
    text_updated_at: datetime | None = None
    media_updated_at: datetime | None = None
    sent_at: datetime | None = None

    def observe(
        self, 
        event: MessageDomainEvent
    ) -> None:
        self._validate_event(event)
    
        if (
            isinstance(event, MessageOriginRecordedDomainEvent)
            and self.sent_at is not None
        ):
            content_at = event.edited_at or event.sent_at
    
            fills_author = (
                self.author_discord_id is None
                and event.author_discord_id is not None
            )
            fills_webhook = (
                self.webhook_discord_id is None
                and event.webhook_discord_id is not None
            )
            updates_content = self._should_update_content(
                event.content,
                content_at,
            )
    
            if not (fills_author or fills_webhook or updates_content):
                return
    
        if (
            isinstance(event, MessageDeletedDomainEvent)
            and self.deleted_at is not None
        ):
            return
    
        self._apply(event)

    def _should_update_content(
        self,
        content: MessageContentValue | None,
        content_at: datetime,
    ) -> bool:
        return (
            self.deleted_at is None
            and content is not None
            and (
                self._should_update_text(content, content_at)
                or self._should_update_media(content, content_at)
            )
        )

    def _should_update_text(
        self,
        content: MessageContentValue,
        content_at: datetime,
    ) -> bool:
        return content.text is not None and (
            self.text_updated_at is None or content_at > self.text_updated_at
        )

    def _should_update_media(
        self,
        content: MessageContentValue,
        content_at: datetime,
    ) -> bool:
        return content.media is not None and (
            self.media_updated_at is None or content_at > self.media_updated_at
        )
    
    def _update_content(
        self,
        content: MessageContentValue | None,
        content_at: datetime,
    ) -> None:
        if content is None or self.deleted_at is not None:
            return
    
        update_text: bool = self._should_update_text(content, content_at)
        update_media: bool = self._should_update_media(content, content_at)
    
        if not (update_text or update_media):
            return
    
        current: MessageContentValue | None = self.content
        text: MessageTextValue | None = current.text if current is not None else None
        media: tuple[MessageMediaValue, ...] | None = current.media if current is not None else None
    
        if update_text:
            text = content.text
            self.text_updated_at = content_at
    
        if update_media:
            media = content.media
            self.media_updated_at = content_at
    
        self.content = MessageContentValue(text=text, media=media)

    
    def _validate_event(
        self, 
        event: MessageDomainEvent,
    ) -> None:
        self._check_stream(event)

        if (
            self.guild_discord_id is not None
            and self.guild_discord_id != event.guild_discord_id
        ):
            raise DifferentMessagesGuildIdException()
        
        if (
            self.channel_discord_id is not None
            and self.channel_discord_id != event.channel_discord_id
        ):
            raise DifferentMessagesChannelIdException()

        if (
            self.message_discord_id is not None
            and self.message_discord_id != event.message_discord_id
        ):
            raise DifferentMessagesEventsException()

    def _when(self, event: DomainEvent) -> None:
        if not isinstance(event, MessageDomainEvent):
            raise EventTypeIsntBelongToMessageException()
        
        self._validate_event(event)

        match event:
            case MessageCreatedDomainEvent():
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
                
            case MessageDiscoveredInHistoryDomainEvent():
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
                
                self._update_content(
                    event.content, 
                    event.effective_at
                )
                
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
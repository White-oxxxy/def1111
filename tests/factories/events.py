from dataclasses import fields
from datetime import UTC, datetime, timedelta

from src.domain.event.base import DomainEvent
from src.domain.uuid7 import uuid7_native
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.entity import EntityIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import (
    MessageContentValue,
    MessageDiscordIdValue,
    MessageTextValue,
)
from src.domain.values.message.media import (
    MediaContentTypeValue,
    MediaDiscordIdValue,
    MediaFilenameDiscordValue,
    MediaUrlValue,
    MessageMediaKind,
    MessageMediaSource,
    MessageMediaValue,
)
from src.domain.values.reaction.base import (
    EmojiKeyValue,
    EmojiKind,
    ReactionKeyValue,
    ReactionType,
)
from src.domain.values.stage.base import (
    StageInstanceDiscordIdValue,
    StageInstanceTopicNameValue,
)
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.voice.base import VoiceFlagsValue
from src.domain.values.webhook import WebhookDiscordIdValue


def make_event[T: DomainEvent](event_type: type[T]) -> T:
    now = datetime.now(UTC)
    emoji = EmojiKeyValue(EmojiKind.CUSTOM, "123")
    reaction = ReactionKeyValue(UserDiscordIdValue("1"), emoji, ReactionType.BURST)
    unicode_reaction = ReactionKeyValue(
        UserDiscordIdValue("2"),
        EmojiKeyValue(EmojiKind.UNICODE, "👍"),
        ReactionType.NORMAL,
    )
    media = MessageMediaValue(
        media_discord_id=MediaDiscordIdValue(_value="321"),
        kind=MessageMediaKind.GIF,
        source=MessageMediaSource.ATTACHMENT,
        url=MediaUrlValue(_value="https://example.org/a.gif"),
        filename=MediaFilenameDiscordValue(_value="a.gif"),
        content_type=MediaContentTypeValue(_value="image/gif"),
    )

    values = {
        "deleted_event_id": uuid7_native(),
        "guild_discord_id": GuildDiscordIdValue("11"),
        "channel_discord_id": ChannelDiscordIdValue("22"),
        "previous_channel_discord_id": ChannelDiscordIdValue("33"),
        "message_discord_id": MessageDiscordIdValue("44"),
        "observed_at": now,
        "occurred_at": now - timedelta(seconds=1),
        "message_type": 0,
        "author_is_bot": None,
        "sent_at": now - timedelta(seconds=2),
        "edited_at": now,
        "content": MessageContentValue(text=MessageTextValue("Привет"), media=(media,)),
        "author_discord_id": UserDiscordIdValue("55"),
        "webhook_discord_id": WebhookDiscordIdValue("66"),
        "user_discord_id": UserDiscordIdValue("77"),
        "message_author_discord_id": UserDiscordIdValue("88"),
        "reaction": reaction,
        "emoji": emoji,
        "reactions": frozenset((reaction, unicode_reaction)),
        "voice_flags": VoiceFlagsValue(muted=True, suppressed=True),
        "stage_instance_discord_id": StageInstanceDiscordIdValue("99"),
        "topic": StageInstanceTopicNameValue("Тема"),
    }

    payload = {
        field.name: values[field.name]
        for field in fields(event_type)
        if field.init and field.name not in ("aggregate_id", "aggregate_version")
    }

    return event_type(
        aggregate_id=EntityIdValue(uuid7_native()),
        aggregate_version=AggregateVersion(17),
        **payload,
    )

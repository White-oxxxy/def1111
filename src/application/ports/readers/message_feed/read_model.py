from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from src.application.ports.readers.message_feed.exception import (
    InvalidMessageProjectionException,
)
from src.application.ports.readers.read_model import BaseReadModel


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageMedia:
    media_discord_id: str
    kind: Literal["image", "gif", "sticker"]
    source: Literal["attachment", "link", "sticker"]
    filename: str | None = None
    content_type: str | None = None


@dataclass(
    slots=True,
    kw_only=True,
)
class MessageReadModel(BaseReadModel):
    guild_discord_id: str
    channel_discord_id: str
    message_discord_id: str
    aggregate_version: int
    sent_at: datetime | None
    author_discord_id: str | None = None
    webhook_discord_id: str | None = None
    message_type: int | None = None
    author_is_bot: bool | None = None
    edited_at: datetime | None = None
    deleted: bool = False
    text: str | None = field(default=None, repr=False)
    media: tuple[MessageMedia, ...] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if (
            self.aggregate_version < 0
            or not self.guild_discord_id
            or not self.channel_discord_id
            or not self.message_discord_id
            or any(
                t is not None and t.utcoffset() is None
                for t in (self.sent_at, self.edited_at)
            )
        ):
            raise InvalidMessageProjectionException()


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageCursor:
    sent_at_ns: int
    message_discord_id: str


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessagePage:
    messages: tuple[MessageReadModel, ...]
    next_cursor: MessageCursor | None

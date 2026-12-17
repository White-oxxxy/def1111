from dataclasses import dataclass
from datetime import datetime

from src.application.ports.readers.message_feed.exception import (
    InvalidMessageFeedQueryException,
)
from src.application.ports.readers.message_feed.read_model import MessageCursor


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageFeedQuery:
    guild_discord_id: str
    channel_discord_id: str
    start: datetime
    end: datetime
    limit: int = 50
    after: MessageCursor | None = None

    def __post_init__(self) -> None:
        if (
            not self.guild_discord_id
            or not self.channel_discord_id
            or self.start.utcoffset() is None
            or self.end.utcoffset() is None
            or self.start >= self.end
            or not 1 <= self.limit <= 100
        ):
            raise InvalidMessageFeedQueryException()

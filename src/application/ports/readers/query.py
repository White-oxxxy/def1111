from dataclasses import dataclass
from datetime import datetime

from src.application.ports.readers.exception import InvalidAnalyticsQueryException


def validate_limit(limit: int) -> None:
    if type(limit) is not int or not 1 <= limit <= 100:
        raise InvalidAnalyticsQueryException()


@dataclass(frozen=True, slots=True, kw_only=True)
class AnalyticsScope:
    guild_discord_id: str
    channel_discord_ids: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        if not self.guild_discord_id.strip():
            raise InvalidAnalyticsQueryException()

        channels = self.channel_discord_ids
        if channels is not None and (
            not isinstance(channels, tuple)
            or not channels
            or any(not channel.strip() for channel in channels)
        ):
            raise InvalidAnalyticsQueryException()


@dataclass(frozen=True, slots=True, kw_only=True)
class PeriodQuery(AnalyticsScope):
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        AnalyticsScope.__post_init__(self)

        if (
            self.start.utcoffset() is None
            or self.end.utcoffset() is None
            or self.start >= self.end
        ):
            raise InvalidAnalyticsQueryException()


@dataclass(frozen=True, slots=True, kw_only=True)
class PageCursor:
    timestamp_ns: int
    document_id: str

    def __post_init__(self) -> None:
        if type(self.timestamp_ns) is not int or not self.document_id:
            raise InvalidAnalyticsQueryException()


@dataclass(frozen=True, slots=True, kw_only=True)
class PageQuery(PeriodQuery):
    limit: int = 50
    after: PageCursor | None = None

    def __post_init__(self) -> None:
        PeriodQuery.__post_init__(self)
        validate_limit(self.limit)

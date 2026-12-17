from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from src.application.ports.readers.exception import InvalidAnalyticsQueryException
from src.application.ports.readers.query import PeriodQuery, validate_limit
from src.domain.values.reaction.base import ReactionType


class RankingMetric(StrEnum):
    MESSAGES = "messages"
    REACTIONS = "reactions"
    VOICE = "voice"


@dataclass(frozen=True, slots=True, kw_only=True)
class StatisticsQuery(PeriodQuery):
    data_as_of: datetime

    def __post_init__(self) -> None:
        PeriodQuery.__post_init__(self)

        if self.data_as_of.utcoffset() is None or self.data_as_of <= self.start:
            raise InvalidAnalyticsQueryException()

    @property
    def confirmed_end(self) -> datetime:
        return min(self.end, self.data_as_of)


@dataclass(frozen=True, slots=True, kw_only=True)
class ParticipantRankingQuery(StatisticsQuery):
    metric: RankingMetric
    limit: int = 10

    def __post_init__(self) -> None:
        StatisticsQuery.__post_init__(self)
        validate_limit(self.limit)

        if not isinstance(self.metric, RankingMetric):
            raise InvalidAnalyticsQueryException()


@dataclass(frozen=True, slots=True, kw_only=True)
class EmojiTopQuery(PeriodQuery):
    user_id: str | None = None
    reaction_type: ReactionType | None = None
    limit: int = 10

    def __post_init__(self) -> None:
        PeriodQuery.__post_init__(self)
        validate_limit(self.limit)


@dataclass(frozen=True, slots=True, kw_only=True)
class MemberStatisticsQuery(StatisticsQuery):
    user_id: str
    emoji_limit: int = 10

    def __post_init__(self) -> None:
        StatisticsQuery.__post_init__(self)
        validate_limit(self.emoji_limit)

        if not self.user_id.strip():
            raise InvalidAnalyticsQueryException()

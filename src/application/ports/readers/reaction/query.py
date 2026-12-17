from dataclasses import dataclass

from src.application.ports.readers.exception import InvalidAnalyticsQueryException
from src.application.ports.readers.query import AnalyticsScope, PageQuery
from src.domain.values.reaction.base import ReactionType


@dataclass(frozen=True, slots=True, kw_only=True)
class ReactionHistoryQuery(PageQuery):
    message_id: str | None = None
    actor_id: str | None = None
    action: str | None = None
    reaction_type: ReactionType | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class ActiveReactionsQuery(AnalyticsScope):
    message_id: str

    def __post_init__(self) -> None:
        AnalyticsScope.__post_init__(self)

        if not self.message_id:
            raise InvalidAnalyticsQueryException()

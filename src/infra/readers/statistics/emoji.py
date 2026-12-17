from collections import defaultdict
from dataclasses import dataclass, field
from typing import override

from src.application.ports.readers.statistics.query import EmojiTopQuery
from src.application.ports.readers.statistics.read_model import EmojiStatistics
from src.application.ports.readers.statistics.reader import EmojiTopReader
from src.domain.values.reaction.base import EmojiKind, ReactionType
from src.infra.readers.statistics.aggregations import AnalyticsReports


@dataclass
class _Counts:
    users: set[str] = field(default_factory=set)
    normal: int = 0
    burst: int = 0


@dataclass
class EmojiTotals:
    _counts: dict[tuple[EmojiKind, str], _Counts] = field(
        default_factory=lambda: defaultdict(_Counts)
    )

    def add(
        self,
        key: dict[str, str],
        count: int,
    ) -> None:
        counts = self._counts[EmojiKind(key["emoji_kind"]), key["emoji_value"]]
        counts.users.add(key["actor_id"])

        if ReactionType(key["reaction_type"]) is ReactionType.NORMAL:
            counts.normal += count
        else:
            counts.burst += count

    def top(self, limit: int) -> tuple[EmojiStatistics, ...]:
        items = [
            EmojiStatistics(
                emoji_kind=kind,
                emoji_value=value,
                additions=counts.normal + counts.burst,
                unique_users=len(counts.users),
                normal=counts.normal,
                burst=counts.burst,
            )
            for (kind, value), counts in self._counts.items()
        ]
        items.sort(
            key=lambda item: (-item.additions, item.emoji_kind, item.emoji_value)
        )

        return tuple(items[:limit])


@dataclass
class ElasticsearchEmojiTopReader(EmojiTopReader):
    _reports: AnalyticsReports

    @override
    async def read(self, query: EmojiTopQuery) -> tuple[EmojiStatistics, ...]:
        async with self._reports.open("emoji-top", query) as aggregations:
            totals = EmojiTotals()
            buckets = aggregations.additions(
                query,
                "emoji_kind",
                "emoji_value",
                "actor_id",
                "reaction_type",
                user_id=query.user_id,
                reaction_type=query.reaction_type,
            )

            async for bucket in buckets:
                totals.add(bucket["key"], bucket["doc_count"])

            return totals.top(query.limit)

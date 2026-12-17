from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import override

from src.application.ports.readers.exception import InvalidAnalyticsDocumentException
from src.application.ports.readers.statistics.query import (
    MemberStatisticsQuery,
    StatisticsQuery,
)
from src.application.ports.readers.statistics.read_model import (
    ActivityStatistics,
    MemberChannelStatistics,
    MemberStatistics,
)
from src.application.ports.readers.statistics.reader import StatisticsReader
from src.infra.readers.statistics.aggregations import AnalyticsReports
from src.infra.readers.statistics.emoji import EmojiTotals


def _voice_statistics(changes: dict[int, int]) -> tuple[timedelta, timedelta, int]:
    previous = online = peak = duration = occupied = 0

    for timestamp, delta in sorted(changes.items()):
        elapsed = timestamp - previous
        duration += online * elapsed

        if online:
            occupied += elapsed

        previous = timestamp
        online += delta
        peak = max(online, peak)

        if online < 0:
            raise InvalidAnalyticsDocumentException()

    if online:
        raise InvalidAnalyticsDocumentException()

    return timedelta(microseconds=duration), timedelta(microseconds=occupied), peak


@dataclass
class ElasticsearchStatisticsReader(StatisticsReader):
    _reports: AnalyticsReports

    @override
    async def read(self, query: StatisticsQuery) -> ActivityStatistics:
        async with self._reports.open("activity-statistics", query) as aggregations:
            period = replace(query, end=query.confirmed_end)
            messages = await aggregations.message_total(period)
            authors = await aggregations.message_counts(period)
            additions = reactors = 0

            async for bucket in aggregations.additions(period, "actor_id"):
                additions += bucket["doc_count"]
                reactors += 1

            changes = await aggregations.voice_boundaries(period)
            duration, occupied, peak = _voice_statistics(changes)

            return ActivityStatistics(
                data_as_of=query.confirmed_end,
                messages=messages,
                unique_authors=len(authors),
                reaction_additions=additions,
                unique_reactors=reactors,
                voice_duration=duration,
                voice_occupied=occupied,
                peak_online=peak,
            )

    @override
    async def read_member(self, query: MemberStatisticsQuery) -> MemberStatistics:
        async with self._reports.open("member-statistics", query) as aggregations:
            period = replace(query, end=query.confirmed_end)
            messages = await aggregations.message_counts(period, user_id=query.user_id)
            voice = await aggregations.voice_durations(period, user_id=query.user_id)
            additions: Counter[str] = Counter()
            emojis: dict[str, EmojiTotals] = defaultdict(EmojiTotals)
            totals = EmojiTotals()
            buckets = aggregations.additions(
                period,
                "channel_id",
                "emoji_kind",
                "emoji_value",
                "actor_id",
                "reaction_type",
                user_id=query.user_id,
            )

            async for bucket in buckets:
                key = bucket["key"]
                channel = key["channel_id"]
                count = bucket["doc_count"]
                additions[channel] += count
                emojis[channel].add(key, count)
                totals.add(key, count)

            channels = sorted(messages.keys() | voice.keys() | additions.keys())

            return MemberStatistics(
                user_id=query.user_id,
                data_as_of=query.confirmed_end,
                channels=tuple(
                    MemberChannelStatistics(
                        channel_id=channel,
                        messages=messages.get(channel, 0),
                        reaction_additions=additions[channel],
                        voice_duration=voice.get(channel, timedelta()),
                        top_emojis=emojis[channel].top(query.emoji_limit),
                    )
                    for channel in channels
                ),
                top_emojis=totals.top(query.emoji_limit),
            )

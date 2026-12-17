from dataclasses import dataclass, replace
from datetime import timedelta
from typing import override

from src.application.ports.readers.statistics.query import (
    ParticipantRankingQuery,
    RankingMetric,
)
from src.application.ports.readers.statistics.read_model import ParticipantStatistics
from src.application.ports.readers.statistics.reader import ParticipantRankingReader
from src.infra.readers.statistics.aggregations import AnalyticsReports


@dataclass
class ElasticsearchParticipantRankingReader(ParticipantRankingReader):
    _reports: AnalyticsReports

    @override
    async def read(
        self, query: ParticipantRankingQuery
    ) -> tuple[ParticipantStatistics, ...]:
        async with self._reports.open("participant-ranking", query) as aggregations:
            period = replace(query, end=query.confirmed_end)
            messages = await aggregations.message_counts(period)
            reactions = {
                bucket["key"]["actor_id"]: bucket["doc_count"]
                async for bucket in aggregations.additions(period, "actor_id")
            }
            voice = await aggregations.voice_durations(period)

            match query.metric:
                case RankingMetric.MESSAGES:
                    users = sorted(messages, key=lambda uid: (-messages[uid], uid))
                case RankingMetric.REACTIONS:
                    users = sorted(reactions, key=lambda uid: (-reactions[uid], uid))
                case RankingMetric.VOICE:
                    users = sorted(voice, key=lambda uid: (-voice[uid], uid))

            return tuple(
                ParticipantStatistics(
                    user_id=user_id,
                    messages=messages.get(user_id, 0),
                    reaction_additions=reactions.get(user_id, 0),
                    voice_duration=voice.get(user_id, timedelta()),
                )
                for user_id in users[: query.limit]
            )

    @override
    async def most_active(
        self, query: ParticipantRankingQuery
    ) -> ParticipantStatistics | None:
        participants = await self.read(replace(query, limit=1))

        return participants[0] if participants else None

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from src.application.ports.readers.exception import InvalidAnalyticsDocumentException
from src.application.ports.readers.query import PeriodQuery
from src.application.ports.readers.statistics.exception import StatisticsException
from src.application.ports.readers.statistics.query import (
    EmojiTopQuery,
    StatisticsQuery,
)
from src.domain.values.reaction.base import ReactionType
from src.infra.adapters.elasticsearch.adapter import (
    ElasticsearchAdapter,
    ElasticsearchSnapshot,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchIndex
from src.infra.projections.indices import AnalyticsIndex, AnalyticsIndices
from src.infra.projections.message import MessageIndex
from src.infra.readers.base import reading
from src.infra.readers.filters import (
    Filter,
    missing,
    overlap,
    period,
    scope_filters,
    terms,
)

_BUCKET_SIZE = 500
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_MICROSECOND = timedelta(microseconds=1)

_INTERVAL = """
long micros(def value) {
    def time = value.toInstant();
    return time.getEpochSecond() * 1000000L + time.getNano() / 1000L;
}
long lower = params.lower;
long upper = params.upper;
long start = micros(doc['start_at'].value);
long end = doc['end_at'].size() == 0 ? upper : micros(doc['end_at'].value);
start = start < lower ? lower : start;
end = end > upper ? upper : end;
end = end < start ? start : end;
if (params.metric == 'duration') {
    return end - start;
}
return params.metric == 'start' ? start : end;
"""


def _interval_script(query: StatisticsQuery, metric: str) -> Filter:
    return {
        "source": _INTERVAL,
        "params": {
            "lower": (query.start.astimezone(UTC) - _EPOCH) // _MICROSECOND,
            "upper": (query.confirmed_end.astimezone(UTC) - _EPOCH) // _MICROSECOND,
            "metric": metric,
        },
    }


def _dimension(field: str) -> Filter:
    return {field: {"terms": {"field": field}}}


@dataclass
class AnalyticsAggregations:
    _adapter: ElasticsearchAdapter
    _indices: AnalyticsIndices
    _messages: MessageIndex
    _snapshot: ElasticsearchSnapshot

    async def _buckets(
        self,
        index: ElasticsearchIndex,
        filters: list[Filter],
        sources: list[Filter],
        *,
        key_type: type[str | int] = str,
        metrics: Filter | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        composite: Filter = {"size": _BUCKET_SIZE, "sources": sources}

        while True:
            result = await self._adapter.search(
                index,
                snapshot=self._snapshot,
                query={"bool": {"filter": filters}},
                size=0,
                aggregations={
                    "groups": {"composite": composite, "aggs": metrics or {}}
                },
            )
            groups = result["aggregations"]["groups"]
            buckets = groups["buckets"]

            for bucket in buckets:
                if any(type(value) is not key_type for value in bucket["key"].values()):
                    raise InvalidAnalyticsDocumentException()
                yield bucket

            after = groups.get("after_key")

            if len(buckets) < _BUCKET_SIZE or after is None:
                return

            if after == composite.get("after"):
                raise InvalidAnalyticsDocumentException()

            composite = {**composite, "after": after}

    async def message_counts(
        self,
        query: PeriodQuery,
        *,
        user_id: str | None = None,
    ) -> dict[str, int]:
        field = "author_discord_id" if user_id is None else "channel_discord_id"
        filters = [
            *scope_filters(query, messages=True),
            period("sent_at", query),
            missing("webhook_discord_id"),
            *terms(author_discord_id=user_id),
        ]

        return {
            bucket["key"][field]: bucket["doc_count"]
            async for bucket in self._buckets(
                self._messages, filters, [_dimension(field)]
            )
        }

    async def message_total(self, query: PeriodQuery) -> int:
        response = await self._adapter.search(
            self._messages,
            snapshot=self._snapshot,
            query={
                "bool": {
                    "filter": [
                        *scope_filters(query, messages=True),
                        period("sent_at", query),
                    ]
                }
            },
            size=0,
            aggregations={"messages": {"value_count": {"field": "message_discord_id"}}},
        )

        return response["aggregations"]["messages"]["value"]

    def additions(
        self,
        query: PeriodQuery,
        *dimensions: str,
        user_id: str | None = None,
        reaction_type: ReactionType | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        return self._buckets(
            self._indices[AnalyticsIndex.REACTION_HISTORY],
            [
                *scope_filters(query),
                period("effective_at", query),
                *terms(action="ADD", actor_id=user_id, reaction_type=reaction_type),
            ],
            [_dimension(field) for field in dimensions],
        )

    async def voice_durations(
        self,
        query: StatisticsQuery,
        *,
        user_id: str | None = None,
    ) -> dict[str, timedelta]:
        field = "user_id" if user_id is None else "channel_id"
        buckets = self._buckets(
            self._indices[AnalyticsIndex.VOICE_SESSIONS],
            [
                *scope_filters(query),
                overlap(query.start, query.confirmed_end),
                *terms(user_id=user_id),
            ],
            [_dimension(field)],
            metrics={
                "duration": {"sum": {"script": _interval_script(query, "duration")}}
            },
        )

        durations: dict[str, timedelta] = {}
        async for bucket in buckets:
            if "duration" not in bucket:
                raise InvalidAnalyticsDocumentException()
            duration = bucket["duration"]["value"]
            if duration > 0:
                durations[bucket["key"][field]] = timedelta(microseconds=duration)

        return durations

    async def voice_boundaries(self, query: StatisticsQuery) -> dict[int, int]:
        changes: dict[int, int] = {}

        for metric, delta in (("start", 1), ("end", -1)):
            buckets = self._buckets(
                self._indices[AnalyticsIndex.VOICE_SESSIONS],
                [*scope_filters(query), overlap(query.start, query.confirmed_end)],
                [
                    {
                        "timestamp": {
                            "terms": {
                                "script": _interval_script(query, metric),
                                "value_type": "long",
                            }
                        }
                    }
                ],
                key_type=int,
            )

            async for bucket in buckets:
                instant = bucket["key"]["timestamp"]
                changes[instant] = changes.get(instant, 0) + delta * bucket["doc_count"]

        return changes


@dataclass
class AnalyticsReports:
    _adapter: ElasticsearchAdapter
    _indices: AnalyticsIndices
    _messages: MessageIndex

    @asynccontextmanager
    async def open(
        self,
        operation: str,
        query: StatisticsQuery | EmojiTopQuery,
    ) -> AsyncGenerator[AnalyticsAggregations]:
        with reading(operation, query, StatisticsException):
            indices = [self._indices[AnalyticsIndex.REACTION_HISTORY]]

            if isinstance(query, StatisticsQuery):
                indices.extend(
                    (self._messages, self._indices[AnalyticsIndex.VOICE_SESSIONS])
                )

            snapshot = await self._adapter.open_snapshot(indices)

            try:
                yield AnalyticsAggregations(
                    self._adapter,
                    self._indices,
                    self._messages,
                    snapshot,
                )

            finally:
                await self._adapter.close_snapshot(snapshot)

import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from src.application.ports.readers.activity_timeline.exception import (
    ActivityTimelineException,
)
from src.application.ports.readers.activity_timeline.query import ActivityTimelineQuery
from src.application.ports.readers.activity_timeline.read_model import ActivityEvent
from src.application.ports.readers.exception import (
    InvalidAnalyticsDocumentException,
    InvalidAnalyticsQueryException,
)
from src.application.ports.readers.statistics.exception import StatisticsException
from src.application.ports.readers.statistics.query import (
    MemberStatisticsQuery,
    StatisticsQuery,
)
from src.infra.adapters.elasticsearch.adapter import (
    ElasticsearchAdapter,
    ElasticsearchSnapshot,
)
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchException,
    ElasticsearchVersionConflictException,
)
from src.infra.adapters.log.constants import LogType
from src.infra.convertors.analytics import AnalyticsDocumentConvertor
from src.infra.projections.activity import ElasticsearchActivityTimelineProjectionWriter
from src.infra.projections.indices import AnalyticsIndices
from src.infra.projections.message import MessageIndex
from src.infra.readers.activity import ElasticsearchActivityTimelineReader
from src.infra.readers.statistics.aggregations import AnalyticsReports
from src.infra.readers.statistics.summary import ElasticsearchStatisticsReader

START = datetime(2026, 1, 1, tzinfo=UTC)
END = START + timedelta(days=1)


@pytest.mark.parametrize("channels", [(), ("",), ("a", " ")])
def test_channel_scope_cannot_silently_expand(channels: tuple[str, ...]) -> None:
    with pytest.raises(InvalidAnalyticsQueryException):
        ActivityTimelineQuery(
            guild_discord_id="g",
            channel_discord_ids=channels,
            start=START,
            end=END,
        )


def test_invalid_period_or_limit() -> None:
    query = ActivityTimelineQuery(guild_discord_id="g", start=START, end=END)
    for limit in (0, -1, 101, True):
        with pytest.raises(InvalidAnalyticsQueryException):
            replace(query, limit=limit)

    with pytest.raises(InvalidAnalyticsQueryException):
        replace(query, guild_discord_id=" ")

    with pytest.raises(InvalidAnalyticsQueryException):
        replace(query, start=END)

    with pytest.raises(InvalidAnalyticsQueryException):
        replace(query, end=END.replace(tzinfo=None))

    with pytest.raises(InvalidAnalyticsQueryException):
        StatisticsQuery(guild_discord_id="g", start=START, end=END, data_as_of=START)

    with pytest.raises(InvalidAnalyticsQueryException):
        MemberStatisticsQuery(
            guild_discord_id="g", start=START, end=END, data_as_of=END, user_id=""
        )


async def test_reader_log_and_error_translation(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="src.infra.readers.base")
    adapter = AsyncMock(spec=ElasticsearchAdapter)
    reader = ElasticsearchActivityTimelineReader(
        adapter, AnalyticsIndices("analytics"), AnalyticsDocumentConvertor()
    )
    query = ActivityTimelineQuery(guild_discord_id="g", start=START, end=END)
    adapter.search.return_value = {"hits": {"hits": []}}
    assert not (await reader.read(query)).items

    private_value = "private-observed-at-value"
    adapter.search.return_value = {
        "hits": {"hits": [{"_source": {"observed_at": private_value}}]}
    }
    with pytest.raises(ActivityTimelineException) as cause:
        await reader.read(query)
    assert isinstance(cause.value.__cause__, InvalidAnalyticsDocumentException)

    adapter.search.side_effect = ElasticsearchException()
    with pytest.raises(ActivityTimelineException) as cause:
        await reader.read(query)
    assert isinstance(cause.value.__cause__, ElasticsearchException)
    assert [row.levelno for row in caplog.records] == [
        logging.DEBUG,
        logging.ERROR,
        logging.ERROR,
    ]

    for row in caplog.records:
        assert vars(row)["guild_discord_id"] == "g"
        assert vars(row)["log_type"] == LogType.DEV
        assert private_value not in str(vars(row))


@pytest.mark.parametrize("sort", [[], [123], ["123", "id"], [True, "id"], [123, 456]])
async def test_reader_rejects_invalid_cursor(sort: list[int | str]) -> None:
    adapter = AsyncMock(spec=ElasticsearchAdapter)
    reader = ElasticsearchActivityTimelineReader(
        adapter, AnalyticsIndices("analytics"), AnalyticsDocumentConvertor()
    )
    query = ActivityTimelineQuery(guild_discord_id="g", start=START, end=END, limit=1)
    adapter.search.return_value = {
        "hits": {"hits": [{"_source": {}, "sort": sort}, {"_source": {}}]}
    }

    with pytest.raises(ActivityTimelineException) as cause:
        await reader.read(query)
    assert isinstance(cause.value.__cause__, ElasticsearchException)


async def test_missing_voice_duration_fails_report() -> None:
    adapter = AsyncMock(spec=ElasticsearchAdapter)
    reports = AnalyticsReports(
        adapter, AnalyticsIndices("analytics"), MessageIndex("messages")
    )
    query = StatisticsQuery(guild_discord_id="g", start=START, end=END, data_as_of=END)
    bucket = {"key": {"user_id": "user"}, "doc_count": 1}
    adapter.search.return_value = {"aggregations": {"groups": {"buckets": [bucket]}}}

    with pytest.raises(StatisticsException) as cause:
        async with reports.open("voice", query) as aggregations:
            await aggregations.voice_durations(query)
    assert isinstance(cause.value.__cause__, InvalidAnalyticsDocumentException)


async def test_projection_retry_and_log(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="src.infra.projections.base")
    adapter = AsyncMock(spec=ElasticsearchAdapter)
    writer = ElasticsearchActivityTimelineProjectionWriter(
        adapter,
        AnalyticsIndices("analytics"),
        AnalyticsDocumentConvertor(),
    )
    event = ActivityEvent(
        event_id=uuid4(),
        guild_id="g",
        event_type="example",
        observed_at=START,
        effective_at=START,
        participants=(),
    )
    await writer.ensure_indices()
    await writer.save(event, version=2)
    assert adapter.index.await_args.args[1].version == 3
    adapter.index.side_effect = ElasticsearchVersionConflictException()
    await writer.save(event, version=2)
    adapter.index.side_effect = ElasticsearchException()
    with pytest.raises(ActivityTimelineException):
        await writer.save(event, version=3)
    assert [row.levelno for row in caplog.records] == [logging.DEBUG] * 3 + [
        logging.ERROR
    ]


async def test_report_closes_snapshot_after_failure() -> None:
    adapter = AsyncMock(spec=ElasticsearchAdapter)
    snapshot = ElasticsearchSnapshot(id="private-id", indices=("messages",))
    adapter.open_snapshot.return_value = snapshot
    adapter.search.side_effect = ElasticsearchException()
    reader = ElasticsearchStatisticsReader(
        AnalyticsReports(
            adapter, AnalyticsIndices("analytics"), MessageIndex("messages")
        ),
    )
    query = StatisticsQuery(guild_discord_id="g", start=START, end=END, data_as_of=END)

    with pytest.raises(StatisticsException) as cause:
        await reader.read(query)
    assert isinstance(cause.value.__cause__, ElasticsearchException)
    adapter.close_snapshot.assert_awaited_once_with(snapshot)

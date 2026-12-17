import logging
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from src.application.ports.readers.message_feed.exception import MessageFeedException
from src.application.ports.readers.message_feed.query import MessageFeedQuery
from src.application.ports.readers.message_feed.read_model import MessageReadModel
from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchException,
    ElasticsearchVersionConflictException,
)
from src.infra.adapters.log.constants import LogType
from src.infra.convertors.message import MessageDocumentConvertor
from src.infra.projections.message import (
    ElasticsearchMessageProjectionWriter,
    MessageIndex,
)
from src.infra.readers.message import ElasticsearchMessageFeedReader


async def test_projection_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(
        logging.DEBUG, logger=ElasticsearchMessageProjectionWriter.__module__
    )
    adapter = AsyncMock(spec=ElasticsearchAdapter)
    writer = ElasticsearchMessageProjectionWriter(
        adapter,
        MessageIndex("messages"),
        MessageDocumentConvertor(),
    )
    message = MessageReadModel(
        guild_discord_id="1",
        channel_discord_id="2",
        message_discord_id="3",
        aggregate_version=4,
        sent_at=datetime.now(UTC),
        text="private content",
    )

    await writer.ensure_index()
    await writer.save(message)
    adapter.index.side_effect = ElasticsearchVersionConflictException()
    await writer.save(message)
    adapter.index.side_effect = ElasticsearchException()
    with pytest.raises(MessageFeedException):
        await writer.save(message)

    ready, saved, skipped, failed = caplog.records
    assert vars(ready)["index"] == "messages"
    assert vars(saved)["message_discord_id"] == "3"
    assert vars(skipped)["aggregate_version"] == 4
    assert skipped.levelno == logging.DEBUG
    assert skipped.msg != saved.msg
    assert failed.levelno == logging.ERROR
    for record in caplog.records:
        assert vars(record)["log_type"] == LogType.DEV
        assert "private content" not in str(vars(record))


async def test_reader_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger=ElasticsearchMessageFeedReader.__module__)
    adapter = AsyncMock(spec=ElasticsearchAdapter)
    reader = ElasticsearchMessageFeedReader(
        adapter,
        MessageIndex("messages"),
        MessageDocumentConvertor(),
    )
    start = datetime.now(UTC)
    query = MessageFeedQuery(
        guild_discord_id="1",
        channel_discord_id="2",
        start=start,
        end=start + timedelta(days=1),
    )
    adapter.search.return_value = {"hits": {"hits": []}}
    await reader.read(query)
    adapter.search.side_effect = ElasticsearchException()
    with pytest.raises(MessageFeedException):
        await reader.read(query)

    page, failed = caplog.records
    assert vars(page)["message_count"] == 0
    assert vars(page)["has_next_page"] is False
    assert failed.levelno == logging.ERROR
    assert vars(failed)["channel_discord_id"] == "2"
    assert vars(failed)["guild_discord_id"] == "1"

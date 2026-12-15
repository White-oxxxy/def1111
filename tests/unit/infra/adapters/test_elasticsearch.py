from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from elasticsearch import AsyncElasticsearch, TransportError

from src.application.ports.message_feed.exception import (
    InvalidMessageFeedQueryException,
    InvalidMessageProjectionException,
    MessageFeedException,
)
from src.application.ports.message_feed.query import MessageFeedQuery
from src.application.ports.message_feed.read_model import MessageReadModel
from src.infra.adapters.elasticsearch.adapter import ElasticsearchMessageAdapter
from src.infra.adapters.elasticsearch.convertor import MessageDocumentConvertor
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchConfigurationException,
    ElasticsearchDocumentException,
    ElasticsearchException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings


@pytest.mark.parametrize("index", ["*", "other,index", "_all", ""])
def test_invalid_index(index: str) -> None:
    with pytest.raises(ElasticsearchConfigurationException):
        ElasticsearchSettings(url="http://localhost:9200", index=index)


def test_invalid_message() -> None:
    with pytest.raises(InvalidMessageProjectionException):
        MessageReadModel(
            guild_discord_id="1",
            channel_discord_id="2",
            message_discord_id="3",
            aggregate_version=-1,
            sent_at=None,
        )


def test_invalid_period() -> None:
    now = datetime.now(UTC)
    with pytest.raises(InvalidMessageFeedQueryException):
        MessageFeedQuery(
            guild_discord_id="1", channel_discord_id="2", start=now, end=now
        )


async def test_failed_search() -> None:
    client = AsyncMock(spec=AsyncElasticsearch)
    reader = ElasticsearchMessageAdapter(
        client,
        ElasticsearchSettings(url="http://localhost:9200"),
        MessageDocumentConvertor(),
    )
    now = datetime.now(UTC)
    query = MessageFeedQuery(
        guild_discord_id="1",
        channel_discord_id="2",
        start=now,
        end=now + timedelta(days=1),
    )
    client.search.return_value = {"timed_out": True}
    with pytest.raises(ElasticsearchException):
        await reader.read(query)

    client.search.return_value = {
        "timed_out": False,
        "hits": {"hits": [{"_source": {}}]},
    }
    with pytest.raises(ElasticsearchDocumentException):
        await reader.read(query)

    client.search.side_effect = TransportError("unavailable")
    with pytest.raises(MessageFeedException) as error:
        await reader.read(query)
    assert isinstance(error.value.__cause__, TransportError)

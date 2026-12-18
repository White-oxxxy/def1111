from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from dishka import AsyncContainer
from elasticsearch import AsyncElasticsearch

from src.application.ports.readers.message_feed.projection_writer import (
    MessageProjectionWriter,
)
from src.application.ports.readers.message_feed.query import MessageFeedQuery
from src.application.ports.readers.message_feed.read_model import (
    MessageMedia,
    MessageReadModel,
)
from src.application.ports.readers.message_feed.reader import MessageFeedReader
from src.infra.adapters.elasticsearch.adapter import (
    ElasticsearchAdapter,
    ElasticsearchDocument,
)
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchBulkException,
    ElasticsearchException,
    ElasticsearchVersionConflictException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchIndex


async def test_message_feed(container: AsyncContainer, message_index: str) -> None:
    writer = await container.get(MessageProjectionWriter)
    client = await container.get(AsyncElasticsearch)
    start = datetime(2026, 1, 1, 12, 0, 0, 123456, tzinfo=UTC)
    query = MessageFeedQuery(
        guild_discord_id="1",
        channel_discord_id="2",
        start=start,
        end=start + timedelta(days=1),
        limit=1,
    )
    message = MessageReadModel(
        guild_discord_id="1",
        channel_discord_id="2",
        message_discord_id="3",
        aggregate_version=0,
        sent_at=start,
        message_type=7,
        author_is_bot=False,
        text="hello",
        media=(MessageMedia(media_discord_id="8", kind="image", source="attachment"),),
    )
    deleted = replace(
        message, message_discord_id="4", deleted=True, aggregate_version=2
    )
    for item in (
        message,
        deleted,
        replace(deleted, deleted=False, aggregate_version=1),
        replace(deleted, deleted=False),
        replace(message, guild_discord_id="9"),
        replace(message, message_discord_id="5", channel_discord_id="9"),
        replace(message, message_discord_id="6", sent_at=query.end),
        replace(
            message, message_discord_id="7", sent_at=start - timedelta(microseconds=1)
        ),
    ):
        await writer.save(item)

    await client.indices.refresh(index=message_index)
    document = await client.get(index=message_index, id="1:4")
    assert document["_source"]["text"] is None
    assert document["_source"]["media"] is None
    async with container() as request:
        reader = await request.get(MessageFeedReader)
        first = await reader.read(query)
        assert first.messages == (replace(deleted, text=None, media=None),)
        assert first.next_cursor is not None
        second = await reader.read(replace(query, after=first.next_cursor))
        assert second.messages == (message,)
        assert second.next_cursor is None


async def test_generic_index(container: AsyncContainer, message_index: str) -> None:
    adapter = await container.get(ElasticsearchAdapter)
    index = ElasticsearchIndex(message_index)
    mappings = {"dynamic": "strict", "properties": {"score": {"type": "integer"}}}
    with pytest.raises(ElasticsearchException):
        await adapter.get(index, "a")
    await adapter.create_index(index, mappings)
    await adapter.create_index(index, mappings)
    document = ElasticsearchDocument(id="a", source={"score": 5}, version=2)
    await adapter.index(index, document)
    with pytest.raises(ElasticsearchVersionConflictException):
        await adapter.index(index, replace(document, version=1))

    await adapter.bulk(index, [])
    await adapter.bulk(index, [ElasticsearchDocument(id="b", source={"score": 3})])
    with pytest.raises(ElasticsearchBulkException) as error:
        await adapter.bulk(
            index,
            [
                replace(document, id="c"),
                ElasticsearchDocument(id="d", source={"other": 1}),
                document,
            ],
        )
    assert error.value.failed_ids == ("d", "a")
    assert await adapter.get(index, "c") == document.source
    assert await adapter.get(index, "d") is None
    client = await container.get(AsyncElasticsearch)
    await client.indices.refresh(index=index.name)
    result = await adapter.search(
        index,
        query={"match_all": {}},
        size=0,
        aggregations={"total": {"sum": {"field": "score"}}},
    )
    assert "aggregations" in result
    assert result["aggregations"]["total"]["value"] == 13
    assert await adapter.delete(index, "b")
    assert not await adapter.delete(index, "b")
    assert await adapter.get(index, "b") is None


async def test_existing_message_index_gains_observation_fields(
    container: AsyncContainer, message_index: str
) -> None:
    client = await container.get(AsyncElasticsearch)
    await client.indices.create(
        index=message_index,
        mappings={
            "dynamic": "strict",
            "properties": {"text": {"type": "text", "index": False}},
        },
    )
    await client.index(index=message_index, id="old", document={"text": "old"})
    await container.get(MessageProjectionWriter)
    mapping = await client.indices.get_mapping(index=message_index)
    fields = mapping[message_index]["mappings"]["properties"]
    assert fields["message_type"]["type"] == "long"
    assert fields["author_is_bot"]["type"] == "boolean"
    assert (await client.get(index=message_index, id="old"))["_source"] == {
        "text": "old"
    }

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from dishka import AsyncContainer
from elasticsearch import AsyncElasticsearch

from src.application.ports.message_feed.projection_writer import MessageProjectionWriter
from src.application.ports.message_feed.query import MessageFeedQuery
from src.application.ports.message_feed.read_model import MessageMedia, MessageReadModel
from src.application.ports.message_feed.reader import MessageFeedReader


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

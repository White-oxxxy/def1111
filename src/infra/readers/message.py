from dataclasses import dataclass
from datetime import UTC
from typing import override

from src.application.ports.message_feed.exception import MessageFeedException
from src.application.ports.message_feed.query import MessageFeedQuery
from src.application.ports.message_feed.read_model import MessageCursor, MessagePage
from src.application.ports.message_feed.reader import MessageFeedReader
from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.elasticsearch.exception import ElasticsearchException
from src.infra.convertors.message import MessageDocumentConvertor
from src.infra.projections.message import MessageIndex


@dataclass
class ElasticsearchMessageFeedReader(MessageFeedReader):
    _adapter: ElasticsearchAdapter
    _index: MessageIndex
    _convertor: MessageDocumentConvertor

    @override
    async def read(self, query: MessageFeedQuery) -> MessagePage:
        after = query.after

        try:
            response = await self._adapter.search(
                self._index,
                query={
                    "bool": {
                        "filter": [
                            {"term": {"guild_discord_id": query.guild_discord_id}},
                            {"term": {"channel_discord_id": query.channel_discord_id}},
                            {
                                "range": {
                                    "sent_at": {
                                        "gte": query.start.astimezone(UTC).isoformat(),
                                        "lt": query.end.astimezone(UTC).isoformat(),
                                    }
                                }
                            },
                        ]
                    }
                },
                sort=[{"sent_at": "desc"}, {"message_discord_id": "desc"}],
                search_after=[after.sent_at_ns, after.message_discord_id]
                if after
                else None,
                size=query.limit + 1,
            )

        except ElasticsearchException as err:
            raise MessageFeedException() from err

        hits = response["hits"]["hits"]
        cursor = None

        if len(hits) > query.limit:
            timestamp, message_id = hits[query.limit - 1]["sort"]
            cursor = MessageCursor(
                sent_at_ns=timestamp,
                message_discord_id=message_id,
            )

        return MessagePage(
            messages=tuple(
                self._convertor.from_document(hit["_source"])
                for hit in hits[: query.limit]
            ),
            next_cursor=cursor,
        )

import logging
from dataclasses import dataclass
from datetime import UTC
from typing import override

from src.application.ports.readers.message_feed.exception import MessageFeedException
from src.application.ports.readers.message_feed.query import MessageFeedQuery
from src.application.ports.readers.message_feed.read_model import (
    MessageCursor,
    MessagePage,
)
from src.application.ports.readers.message_feed.reader import MessageFeedReader
from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.elasticsearch.exception import ElasticsearchException
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.convertors.message import MessageDocumentConvertor
from src.infra.projections.message import MessageIndex
from src.infra.readers.filters import cursor_values

logger = logging.getLogger(__name__)


@dataclass
class ElasticsearchMessageFeedReader(MessageFeedReader):
    _adapter: ElasticsearchAdapter
    _index: MessageIndex
    _convertor: MessageDocumentConvertor

    @override
    async def read(self, query: MessageFeedQuery) -> MessagePage:
        after = query.after
        fields = {
            "index": self._index.name,
            "guild_discord_id": query.guild_discord_id,
            "channel_discord_id": query.channel_discord_id,
        }
        extra = {
            **fields,
            "limit": query.limit,
            "log_type": LogType.DEV,
        }

        with LogContext(operation="message_feed.read", **fields):
            try:
                response = await self._adapter.search(
                    self._index,
                    query={
                        "bool": {
                            "filter": [
                                {"term": {"guild_discord_id": query.guild_discord_id}},
                                {
                                    "term": {
                                        "channel_discord_id": query.channel_discord_id
                                    }
                                },
                                {
                                    "range": {
                                        "sent_at": {
                                            "gte": query.start.astimezone(
                                                UTC
                                            ).isoformat(),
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
                hits = response["hits"]["hits"]
                cursor = None

                if len(hits) > query.limit:
                    timestamp, message_id = cursor_values(hits[query.limit - 1])
                    cursor = MessageCursor(
                        sent_at_ns=timestamp,
                        message_discord_id=message_id,
                    )

            except ElasticsearchException as err:
                logger.error(
                    msg="Message feed: failed to read page",
                    extra={
                        **extra,
                        "error_type": type(err).__name__,
                    },
                )

                raise MessageFeedException() from err

            try:
                messages = tuple(
                    self._convertor.from_document(hit["_source"])
                    for hit in hits[: query.limit]
                )

            except MessageFeedException as err:
                logger.error(
                    msg="Message feed: failed to convert document",
                    extra={
                        **extra,
                        "error_type": type(err).__name__,
                    },
                )

                raise

            logger.debug(
                msg="Message feed: page read",
                extra={
                    **extra,
                    "message_count": len(messages),
                    "has_next_page": cursor is not None,
                },
            )

            return MessagePage(
                messages=messages,
                next_cursor=cursor,
            )

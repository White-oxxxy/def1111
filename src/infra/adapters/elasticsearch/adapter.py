import logging
from dataclasses import dataclass
from datetime import UTC
from types import TracebackType
from typing import override

from elasticsearch import (
    ApiError,
    AsyncElasticsearch,
    BadRequestError,
    ConflictError,
    TransportError,
)

from src.application.ports.message_feed.projection_writer import MessageProjectionWriter
from src.application.ports.message_feed.query import MessageFeedQuery
from src.application.ports.message_feed.read_model import MessageCursor, MessagePage, MessageReadModel
from src.application.ports.message_feed.reader import MessageFeedReader
from src.infra.adapters.elasticsearch.convertor import MessageDocumentConvertor
from src.infra.adapters.elasticsearch.exception import ElasticsearchException
from src.infra.adapters.elasticsearch.settings import ElasticsearchSettings
from src.infra.adapters.log.constants import LogType

logger = logging.getLogger(__name__)


class _ElasticsearchOperation:
    def __init__(self, operation: str, index: str, **context: str) -> None:
        self._extra = {
            "log_type": LogType.DEV,
            "operation": operation,
            "index": index,
            **context,
        }

    def __enter__(self) -> None:
        pass

    def __exit__(
        self,
        error_type: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if error is None:
            logger.debug(
                msg="Elasticsearch: message operation completed", extra=self._extra
            )
            return

        logger.error(
            msg="Elasticsearch: message operation failed",
            extra={**self._extra, "error": type(error).__name__},
        )
        if isinstance(error, (ApiError, TransportError)):
            raise ElasticsearchException() from error


@dataclass
class ElasticsearchMessageAdapter(MessageFeedReader, MessageProjectionWriter):
    _client: AsyncElasticsearch
    _settings: ElasticsearchSettings
    _convertor: MessageDocumentConvertor

    async def ensure_index(self) -> None:
        with _ElasticsearchOperation("ensure_index", self._settings.index):
            if await self._client.indices.exists(index=self._settings.index):
                return

            try:
                await self._client.indices.create(
                    index=self._settings.index,
                    mappings={
                        "dynamic": "strict",
                        "properties": {
                            "guild_discord_id": {"type": "keyword"},
                            "channel_discord_id": {"type": "keyword"},
                            "message_discord_id": {"type": "keyword"},
                            "author_discord_id": {"type": "keyword"},
                            "webhook_discord_id": {"type": "keyword"},
                            "aggregate_version": {"type": "long"},
                            "sent_at": {"type": "date_nanos"},
                            "edited_at": {"type": "date_nanos"},
                            "deleted": {"type": "boolean"},
                            "text": {"type": "text", "index": False},
                            "media": {"type": "object", "enabled": False},
                        },
                    },
                )
            except BadRequestError as err:
                if err.error != "resource_already_exists_exception":
                    raise

    @override
    async def save(self, message: MessageReadModel) -> None:
        with _ElasticsearchOperation(
            "save",
            self._settings.index,
            guild_discord_id=message.guild_discord_id,
            message_discord_id=message.message_discord_id,
        ):
            try:
                await self._client.index(
                    index=self._settings.index,
                    id=f"{message.guild_discord_id}:{message.message_discord_id}",
                    document=self._convertor.to_document(message),
                    version=message.aggregate_version + 1,
                    version_type="external",
                )
            except ConflictError as err:
                if err.error != "version_conflict_engine_exception":
                    raise

    @override
    async def read(self, query: MessageFeedQuery) -> MessagePage:
        after = query.after
        with _ElasticsearchOperation(
            "read",
            self._settings.index,
            guild_discord_id=query.guild_discord_id,
            channel_discord_id=query.channel_discord_id,
        ):
            response = await self._client.search(
                index=self._settings.index,
                allow_partial_search_results=False,
                track_total_hits=False,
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
            if response["timed_out"]:
                raise ElasticsearchException()

            hits = response["hits"]["hits"]
            cursor = None
            if len(hits) > query.limit:
                timestamp, message_id = hits[query.limit - 1]["sort"]
                cursor = MessageCursor(
                    sent_at_ns=timestamp, message_discord_id=message_id
                )

            return MessagePage(
                messages=tuple(
                    self._convertor.from_document(hit["_source"])
                    for hit in hits[: query.limit]
                ),
                next_cursor=cursor,
            )

import logging
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass

from src.application.ports.readers.exception import (
    AnalyticsException,
    InvalidAnalyticsDocumentException,
)
from src.application.ports.readers.query import AnalyticsScope, PageQuery
from src.application.ports.readers.read_model import Page
from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.elasticsearch.exception import ElasticsearchException
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.convertors.analytics import AnalyticsDocumentConvertor
from src.infra.projections.indices import AnalyticsIndex, AnalyticsIndices
from src.infra.readers.filters import Filter, page_cursor, scope_filters, search_after

logger = logging.getLogger(__name__)


@contextmanager
def reading(
    operation: str,
    query: AnalyticsScope,
    error: type[AnalyticsException],
) -> Generator[None]:
    channels = query.channel_discord_ids
    extra = {
        "operation": operation,
        "guild_discord_id": query.guild_discord_id,
        "channel_discord_ids": query.channel_discord_ids,
        "log_type": LogType.DEV,
    }

    with LogContext(
        operation=operation,
        guild_discord_id=query.guild_discord_id,
        channel_discord_id=channels[0] if channels and len(channels) == 1 else None,
    ):
        try:
            yield

        except (
            ElasticsearchException,
            InvalidAnalyticsDocumentException,
            KeyError,
            TypeError,
            ValueError,
        ) as err:
            logger.error(
                msg="Analytics reader: query failed",
                extra={
                    **extra,
                    "error_type": type(err).__name__,
                },
            )

            raise error() from err

        logger.debug(
            msg="Analytics reader: query completed",
            extra=extra,
        )


@dataclass
class ElasticsearchPageReader:
    _adapter: ElasticsearchAdapter
    _indices: AnalyticsIndices
    _convertor: AnalyticsDocumentConvertor

    async def _page[T](
        self,
        query: PageQuery,
        index: AnalyticsIndex,
        model: type[T],
        *,
        filters: list[Filter],
        timestamp: str,
        identity: str,
        error: type[AnalyticsException],
    ) -> Page[T]:
        with reading(index.value, query, error):
            result = await self._adapter.search(
                self._indices[index],
                query={"bool": {"filter": [*scope_filters(query), *filters]}},
                sort=[{timestamp: "desc"}, {identity: "desc"}],
                search_after=search_after(query.after),
                size=query.limit + 1,
            )
            hits = result["hits"]["hits"]
            cursor = (
                page_cursor(hits[query.limit - 1]) if len(hits) > query.limit else None
            )

            return Page(
                items=tuple(
                    self._convertor.from_document(hit["_source"], model)
                    for hit in hits[: query.limit]
                ),
                next_cursor=cursor,
            )

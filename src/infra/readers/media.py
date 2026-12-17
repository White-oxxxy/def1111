from typing import Any, override

from src.application.ports.readers.exception import InvalidAnalyticsDocumentException
from src.application.ports.readers.media_gallery.exception import MediaGalleryException
from src.application.ports.readers.media_gallery.query import MediaGalleryQuery
from src.application.ports.readers.media_gallery.read_model import (
    GalleryCursor,
    GalleryEntry,
    GalleryPage,
    MessageGallery,
)
from src.application.ports.readers.media_gallery.reader import MediaGalleryReader
from src.infra.projections.indices import AnalyticsIndex
from src.infra.readers.base import ElasticsearchPageReader, reading
from src.infra.readers.filters import (
    page_cursor,
    period,
    scope_filters,
    search_after,
    terms,
)


class ElasticsearchMediaGalleryReader(ElasticsearchPageReader, MediaGalleryReader):
    async def _search(
        self,
        query: MediaGalleryQuery,
        *,
        count_only: bool,
    ) -> tuple[list[dict[str, Any]], int]:
        media_filter = (
            {"term": {"media.kind": query.kind}}
            if query.kind is not None
            else {"match_all": {}}
        )
        filters = [
            *scope_filters(query),
            period("sent_at", query),
            *terms(author_id=query.author_id),
            {"term": {"deleted": False}},
            {"nested": {"path": "media", "query": media_filter}},
        ]
        after = query.after.previous_message if query.after is not None else None
        response = await self._adapter.search(
            self._indices[AnalyticsIndex.MEDIA],
            query={"bool": {"filter": filters}},
            aggregations={
                "media": {
                    "nested": {"path": "media"},
                    "aggs": {"matching": {"filter": media_filter}},
                },
            },
            sort=None if count_only else [{"sent_at": "desc"}, {"message_id": "desc"}],
            search_after=None if count_only else search_after(after),
            size=0 if count_only else query.limit + 2,
        )

        return response["hits"]["hits"], response["aggregations"]["media"]["matching"][
            "doc_count"
        ]

    @override
    async def count(self, query: MediaGalleryQuery) -> int:
        with reading("media-gallery-count", query, MediaGalleryException):
            _, total = await self._search(query, count_only=True)

            return total

    @override
    async def read(self, query: MediaGalleryQuery) -> GalleryPage:
        with reading("media-gallery", query, MediaGalleryException):
            hits, total = await self._search(query, count_only=False)
            entries: list[GalleryEntry] = []
            cursor = query.after
            previous = cursor.previous_message if cursor else None

            for hit in hits:
                message = self._convertor.from_document(hit["_source"], MessageGallery)

                if message.sent_at is None or message.deleted or not message.media:
                    raise InvalidAnalyticsDocumentException()

                items = tuple(
                    item
                    for item in message.media
                    if query.kind is None or item.kind == query.kind
                )
                offset = (
                    cursor.offset
                    if cursor and cursor.message_id == message.message_id
                    else 0
                )

                for position, item in enumerate(items[offset:], start=offset):
                    if len(entries) == query.limit:
                        return GalleryPage(
                            items=tuple(entries),
                            total=total,
                            next_cursor=GalleryCursor(
                                previous_message=previous,
                                message_id=message.message_id,
                                offset=position,
                            ),
                        )

                    entries.append(
                        GalleryEntry(
                            guild_id=message.guild_id,
                            channel_id=message.channel_id,
                            message_id=message.message_id,
                            author_id=message.author_id,
                            sent_at=message.sent_at,
                            media=item,
                        )
                    )

                previous = page_cursor(hit)

            return GalleryPage(items=tuple(entries), total=total, next_cursor=None)

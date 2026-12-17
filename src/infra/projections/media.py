from typing import override

from src.application.ports.readers.media_gallery.exception import MediaGalleryException
from src.application.ports.readers.media_gallery.projection_writer import (
    MediaGalleryProjectionWriter,
)
from src.application.ports.readers.media_gallery.read_model import MessageGallery
from src.infra.projections.base import ElasticsearchProjectionWriter
from src.infra.projections.indices import AnalyticsIndex


class ElasticsearchMediaGalleryProjectionWriter(
    ElasticsearchProjectionWriter, MediaGalleryProjectionWriter
):
    indices = (AnalyticsIndex.MEDIA,)
    error = MediaGalleryException

    @override
    async def save(self, item: MessageGallery, *, version: int) -> None:
        await self._save(
            AnalyticsIndex.MEDIA,
            f"{item.guild_id}:{item.message_id}",
            item,
            version,
        )

import logging
from dataclasses import dataclass
from typing import override
from uuid import UUID

from httpx2 import AsyncClient, HTTPError

from src.application.ports.media_source.exception import MediaSourceConflictException
from src.application.ports.media_source.port import MediaSource
from src.application.ports.media_storage.port import MediaFile
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.adapters.media_source.exception import CollectorMediaException

logger = logging.getLogger(__name__)


@dataclass
class CollectorMediaSourceAdapter(MediaSource):
    _client: AsyncClient

    @override
    async def download(self, capture_id: UUID, *, size_bytes: int) -> MediaFile:
        with LogContext(operation="collector.media.download", aggregate_id=capture_id):
            try:
                async with self._client.stream(
                    "GET",
                    str(capture_id),
                    headers={"Accept-Encoding": "identity"},
                ) as response:
                    response.raise_for_status()
                    data = bytearray()
                    oversized = False
                    async for chunk in response.aiter_bytes():
                        if len(data) + len(chunk) > size_bytes:
                            oversized = True
                            break

                        data.extend(chunk)

                    content_type = response.headers.get("Content-Type", "")

                if oversized:
                    raise MediaSourceConflictException()

                if response.status_code != 200 or len(data) != size_bytes:
                    raise CollectorMediaException()

            except HTTPError as err:
                logger.warning(
                    msg="Collector: media download failed",
                    extra={
                        "aggregate_id": capture_id,
                        "error_type": type(err).__name__,
                        "log_type": LogType.DEV,
                    },
                )

                raise CollectorMediaException() from err

            logger.debug(
                msg="Collector: received media",
                extra={
                    "aggregate_id": capture_id,
                    "log_type": LogType.DEV,
                },
            )

            return MediaFile(data=bytes(data), content_type=content_type)

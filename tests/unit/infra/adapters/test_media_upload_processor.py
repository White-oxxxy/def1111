from asyncio import CancelledError
from contextlib import nullcontext
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from src.application.ports.event_bus import EventBus
from src.application.ports.media_source.port import MediaSource
from src.application.ports.media_storage.metadata import (
    MediaFileDataMapper,
    MediaUpload,
    MediaUploadLease,
    UploadState,
)
from src.application.ports.media_storage.port import MediaFile, MediaStorage
from src.application.ports.media_storage.reference import MediaReference
from src.application.ports.transactional_manager import TransactionalManager
from src.infra.adapters.media_files.processor import MediaUploadProcessor
from src.infra.adapters.media_files.settings import MediaUploadSettings


@pytest.mark.parametrize("failure", ["cancelled", "lost_lease", "readback_mismatch"])
async def test_unconfirmed_transfer_cannot_release_collector_copy(failure: str) -> None:
    media = MediaFile(data=b"image", content_type="image/gif")
    upload = MediaUpload(
        reference=MediaReference(
            guild_id="11",
            message_id="44",
            source="attachment",
            media_id="321",
        ),
        capture_id=uuid4(),
        content_type=media.content_type,
        size_bytes=len(media.data),
        checksum=media.metadata.checksum,
    )
    lease = MediaUploadLease(upload=upload, token=uuid4(), attempts=1)
    files = AsyncMock(spec=MediaFileDataMapper)
    files.claim.return_value = lease
    source = AsyncMock(spec=MediaSource)
    source.download.return_value = media
    storage = AsyncMock(spec=MediaStorage)
    bus = AsyncMock(spec=EventBus)
    manager = MagicMock(spec=TransactionalManager)
    manager.transaction.return_value = nullcontext()
    processor = MediaUploadProcessor(
        _media_files=files,
        _media_source=source,
        _media_storage=storage,
        _event_bus=bus,
        _transactional_manager=manager,
        _settings=MediaUploadSettings(),
    )

    if failure == "cancelled":
        storage.inspect.return_value = None
        storage.upload.side_effect = CancelledError()
        with pytest.raises(CancelledError):
            await processor.process_next()
        files.mark_ready.assert_not_awaited()
        files.record_failure.assert_not_awaited()

    elif failure == "lost_lease":
        storage.inspect.return_value = media.metadata
        files.mark_ready.return_value = False
        assert await processor.process_next() is None
        files.mark_ready.assert_awaited_once_with(lease)
        source.download.assert_not_awaited()

    else:
        corrupt = MediaFile(data=b"other", content_type=media.content_type)
        storage.inspect.side_effect = [None, corrupt.metadata]
        files.record_failure.return_value = True
        assert await processor.process_next() == UploadState.FAILED
        files.mark_ready.assert_not_awaited()
        files.record_failure.assert_awaited_once_with(
            lease, error_code="MediaIntegrityException", retry_after=None
        )

    bus.publish_media_stored.assert_not_awaited()

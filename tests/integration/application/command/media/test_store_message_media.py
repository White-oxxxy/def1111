from collections.abc import AsyncIterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from dishka import AsyncContainer
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from types_aiobotocore_s3.client import S3Client

from src.application.command.message.observe_message_deleted.command import (
    ObserveMessageDeletedCommand,
)
from src.application.command.message.observe_message_deleted.handler import (
    ObserveMessageDeletedCommandHandler,
)
from src.application.ports.event_bus import EventBus
from src.application.ports.media_source.exception import MediaSourceException
from src.application.ports.media_source.port import MediaSource
from src.application.ports.media_storage.metadata import (
    MediaFileDataMapper,
    UploadState,
)
from src.application.ports.media_storage.port import MediaFile, MediaStorage
from src.application.ports.media_storage.reference import MediaReference
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.media_files.handler import MediaStagedHandler
from src.infra.adapters.media_files.processor import MediaUploadProcessor
from src.infra.adapters.media_files.settings import MediaUploadSettings
from src.infra.adapters.message_broker.integration_events.media import (
    MediaStagedIntegrationEvent,
    MediaStoredIntegrationEvent,
)
from src.infra.db.models.media_file import MediaFileModel
from src.infra.db.models.outbox import OutboxMessageModel
from tests.fixtures.processors import Processors

MEDIA = MediaFile(data=b"image", content_type="image/gif")
REFERENCE = MediaReference(
    guild_id="11",
    message_id="44",
    source="attachment",
    media_id="321",
)


@pytest.fixture
def staged() -> MediaStagedIntegrationEvent:
    capture_id = uuid4()

    return MediaStagedIntegrationEvent(
        aggregate_id=str(capture_id),
        capture_id=capture_id,
        observation_id=uuid4(),
        guild_id=REFERENCE.guild_id,
        message_id=REFERENCE.message_id,
        source=REFERENCE.source,
        media_id=REFERENCE.media_id,
        content_type=MEDIA.content_type,
        size_bytes=len(MEDIA.data),
        checksum=sha256(MEDIA.data).hexdigest(),
    )


@pytest.fixture
async def processor(
    scope: AsyncContainer,
    session: AsyncSession,
    staged: MediaStagedIntegrationEvent,
    media_bucket: str,
    config_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[MediaUploadProcessor]:
    async def download(request: web.Request) -> web.Response:
        assert not session.in_transaction()
        assert request.headers["Authorization"] == "Bearer test"
        assert request.match_info["capture_id"] == str(staged.capture_id)

        return web.Response(body=MEDIA.data, content_type=MEDIA.content_type)

    app = web.Application()
    app.router.add_get("/media/{capture_id}", download)
    async with TestServer(app) as server:
        with config_path.open("a") as file:
            file.write(f'[collector]\nurl = "{server.make_url("/media/")}"\n')
        monkeypatch.setenv("COLLECTOR_MEDIA_TOKEN", "test")
        client = await scope.get(S3Client)
        await client.create_bucket(Bucket=media_bucket)

        try:
            yield await scope.get(MediaUploadProcessor)

        finally:
            await client.delete_object(Bucket=media_bucket, Key=REFERENCE.object_key)
            await client.delete_bucket(Bucket=media_bucket)


async def receive(
    processors: Processors,
    scope: AsyncContainer,
    staged: MediaStagedIntegrationEvent,
) -> MessageStatus | None:
    async with processors.manager.transaction():
        await processors.inbox.add(staged, subscription=InboxSubscription.COMMAND)

    inbox = processors.media_inbox(await scope.get(MediaStagedHandler))

    return await inbox.process_next()


async def test_transfer_after_message_deletion_and_repeat_confirmation(
    scope: AsyncContainer,
    session: AsyncSession,
    processors: Processors,
    processor: MediaUploadProcessor,
    staged: MediaStagedIntegrationEvent,
) -> None:
    delete = await scope.get(ObserveMessageDeletedCommandHandler)
    async with session.begin():
        await delete.handle(
            ObserveMessageDeletedCommand(
                observation_id=uuid4(),
                guild_id=REFERENCE.guild_id,
                channel_id="22",
                message_id=REFERENCE.message_id,
                observed_at=datetime.now(UTC),
            )
        )

    assert await receive(processors, scope, staged) == MessageStatus.PROCESSED
    assert await processor.process_next() == UploadState.READY
    assert await processor.process_next() is None
    storage = await scope.get(MediaStorage)
    assert await storage.download(REFERENCE.object_key) == MEDIA

    again = replace(staged, event_id=uuid4())
    assert await receive(processors, scope, again) == MessageStatus.PROCESSED
    assert await processor.process_next() is None
    async with session.begin():
        row = (await session.scalars(select(MediaFileModel))).one()
        assert row.file_id == REFERENCE.file_id
        assert row.capture_id == staged.capture_id
        assert row.status == "READY"
        assert row.attempts == 1
        assert row.lease_token is None
        events = await processors.outbox.to_publish()
        receipts = [e for e in events if isinstance(e, MediaStoredIntegrationEvent)]
        assert len(receipts) == 2
        assert receipts[0].event_id != receipts[1].event_id
        for event in receipts:
            assert event.capture_id == staged.capture_id
            assert event.size_bytes == staged.size_bytes
            assert event.checksum == staged.checksum
            assert event.message_id == staged.message_id
            assert event.guild_id == staged.guild_id
            assert event.media_id == staged.media_id
            assert event.source == staged.source


async def test_outbox_failure_recovers_without_second_download(
    processors: Processors,
    processor: MediaUploadProcessor,
    staged: MediaStagedIntegrationEvent,
    scope: AsyncContainer,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert await receive(processors, scope, staged) == MessageStatus.PROCESSED
    bus = await scope.get(EventBus)
    storage = await scope.get(MediaStorage)
    with monkeypatch.context() as patch:
        failure = AsyncMock(side_effect=RuntimeError("outbox unavailable"))
        patch.setattr(bus, "publish_media_stored", failure)
        with pytest.raises(RuntimeError, match="outbox unavailable"):
            await processor.process_next()

    assert await storage.download(REFERENCE.object_key) == MEDIA
    assert await processor.process_next() is None
    async with session.begin():
        assert await session.scalar(select(OutboxMessageModel)) is None
        assert await session.scalar(select(MediaFileModel.status)) == "PROCESSING"
        await session.execute(
            update(MediaFileModel).values(lease_until=func.now() - timedelta(minutes=1))
        )

    source = await scope.get(MediaSource)
    unexpected = AsyncMock(side_effect=AssertionError)
    monkeypatch.setattr(source, "download", unexpected)
    monkeypatch.setattr(storage, "upload", unexpected)
    assert await processor.process_next() == UploadState.READY
    unexpected.assert_not_awaited()
    async with session.begin():
        assert await session.scalar(select(MediaFileModel.attempts)) == 2
        assert (
            await session.scalar(select(OutboxMessageModel.event_type))
            == "media.stored"
        )


async def test_expired_worker_cannot_confirm_or_release_new_lease(
    scope: AsyncContainer,
    session: AsyncSession,
    processors: Processors,
    staged: MediaStagedIntegrationEvent,
) -> None:
    assert await receive(processors, scope, staged) == MessageStatus.PROCESSED
    files = await scope.get(MediaFileDataMapper)
    duration = timedelta(minutes=5)
    async with session.begin():
        old = await files.claim(duration)
        assert old is not None

    assert (
        await receive(processors, scope, replace(staged, event_id=uuid4()))
        == MessageStatus.PROCESSED
    )
    async with session.begin():
        assert await files.claim(duration) is None
        await session.execute(
            update(MediaFileModel).values(lease_until=func.now() - timedelta(minutes=1))
        )
        assert not await files.mark_ready(old)
        new = await files.claim(duration)
        assert new is not None
        assert old.token != new.token
        assert not await files.mark_ready(old)
        assert not await files.record_failure(old, error_code="stale", retry_after=None)
        assert await files.mark_ready(new)


async def test_conflicting_capture_and_deleted_file_are_rejected(
    scope: AsyncContainer,
    session: AsyncSession,
    processors: Processors,
    staged: MediaStagedIntegrationEvent,
) -> None:
    assert await receive(processors, scope, staged) == MessageStatus.PROCESSED
    for changes in ({"media_id": "other"}, {"checksum": "0" * 64}, {"checksum": "bad"}):
        event = replace(staged, event_id=uuid4(), **changes)
        assert await receive(processors, scope, event) == MessageStatus.FAILED

    async with session.begin():
        await session.execute(
            update(MediaFileModel).values(deleted_at=datetime.now(UTC))
        )

    event = replace(staged, event_id=uuid4())
    assert await receive(processors, scope, event) == MessageStatus.FAILED
    files = await scope.get(MediaFileDataMapper)
    async with session.begin():
        assert await files.claim(timedelta(minutes=1)) is None
        assert await session.scalar(select(OutboxMessageModel)) is None


async def test_conflicting_s3_object_is_never_overwritten(
    processors: Processors,
    processor: MediaUploadProcessor,
    staged: MediaStagedIntegrationEvent,
    scope: AsyncContainer,
    session: AsyncSession,
) -> None:
    storage = await scope.get(MediaStorage)
    other = replace(MEDIA, data=b"other")
    await storage.upload(REFERENCE.object_key, other)
    assert await receive(processors, scope, staged) == MessageStatus.PROCESSED
    assert await processor.process_next() == UploadState.FAILED
    assert await processor.process_next() is None
    assert await storage.download(REFERENCE.object_key) == other
    async with session.begin():
        assert await session.scalar(select(OutboxMessageModel)) is None
        row = (await session.scalars(select(MediaFileModel))).one()
        assert row.last_error_code == "MediaIntegrityException"
        assert row.lease_token is None

    await storage.delete(REFERENCE.object_key)
    files = await scope.get(MediaFileDataMapper)
    async with session.begin():
        assert await files.requeue(REFERENCE.file_id)

    async with session.begin():
        result = await session.execute(
            select(MediaFileModel, func.now()).where(
                MediaFileModel.file_id == REFERENCE.file_id
            )
        )
        queued, now = result.one()
        assert queued.status == "PENDING"
        assert queued.next_attempt_at is not None and queued.next_attempt_at <= now
        assert queued.attempts == 0
        assert queued.last_error_code is None

    assert await processor.process_next() == UploadState.READY


async def test_temporary_failure_schedules_retry_and_stops_at_limit(
    processors: Processors,
    processor: MediaUploadProcessor,
    staged: MediaStagedIntegrationEvent,
    scope: AsyncContainer,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert await receive(processors, scope, staged) == MessageStatus.PROCESSED
    source = await scope.get(MediaSource)
    monkeypatch.setattr(
        source, "download", AsyncMock(side_effect=MediaSourceException())
    )
    settings = await scope.get(MediaUploadSettings)
    assert await processor.process_next() == UploadState.PENDING
    assert await processor.process_next() is None

    async with session.begin():
        row = (await session.scalars(select(MediaFileModel))).one()
        assert row.next_attempt_at is not None
        assert row.attempts == 1
        assert row.lease_until is None
        row.next_attempt_at = func.now() - timedelta(minutes=1)
        row.attempts = settings.max_attempts - 1

    assert await processor.process_next() == UploadState.FAILED
    assert (
        await receive(processors, scope, replace(staged, event_id=uuid4()))
        == MessageStatus.PROCESSED
    )
    assert await processor.process_next() is None
    async with session.begin():
        assert await session.scalar(select(OutboxMessageModel)) is None
        assert await session.scalar(select(MediaFileModel.status)) == "FAILED"


async def test_concurrent_worker_skips_locked_capture(
    container: AsyncContainer,
    scope: AsyncContainer,
    session: AsyncSession,
    processors: Processors,
    staged: MediaStagedIntegrationEvent,
) -> None:
    assert await receive(processors, scope, staged) == MessageStatus.PROCESSED
    files = await scope.get(MediaFileDataMapper)
    duration = timedelta(minutes=2)
    async with (
        session.begin(),
        AsyncSession(session.bind) as worker,
        container(context={AsyncSession: worker}) as request,
        worker.begin(),
    ):
        other = await request.get(MediaFileDataMapper)
        assert await files.claim(duration) is not None
        assert await other.claim(duration) is None


async def test_source_integrity_failure_blocks_upload_and_confirmation(
    processors: Processors,
    processor: MediaUploadProcessor,
    staged: MediaStagedIntegrationEvent,
    scope: AsyncContainer,
    session: AsyncSession,
) -> None:
    invalid = replace(staged, checksum="0" * 64)
    assert await receive(processors, scope, invalid) == MessageStatus.PROCESSED
    assert await processor.process_next() == UploadState.FAILED
    storage = await scope.get(MediaStorage)
    assert await storage.inspect(REFERENCE.object_key) is None
    assert await session.scalar(select(OutboxMessageModel)) is None


async def test_concurrent_write_is_verified_before_confirmation(
    processors: Processors,
    processor: MediaUploadProcessor,
    staged: MediaStagedIntegrationEvent,
    scope: AsyncContainer,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert await receive(processors, scope, staged) == MessageStatus.PROCESSED
    storage = await scope.get(MediaStorage)
    upload = storage.upload
    other = replace(MEDIA, data=b"other")

    async def concurrent_upload(key: str, media: MediaFile) -> None:
        assert not session.in_transaction()
        await upload(key, other)
        await upload(key, media)

    monkeypatch.setattr(storage, "upload", concurrent_upload)
    assert await processor.process_next() == UploadState.FAILED
    assert await storage.download(REFERENCE.object_key) == other
    assert await session.scalar(select(OutboxMessageModel)) is None

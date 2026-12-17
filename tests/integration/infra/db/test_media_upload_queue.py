from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.media_storage.metadata import (
    MediaReservation,
    MediaUpload,
)
from src.application.ports.media_storage.reference import MediaReference
from src.infra.adapters.media_files.adapter import SQLAlchemyMediaFileDataMapper


def make_upload(media_id: str) -> MediaUpload:
    return MediaUpload(
        reference=MediaReference(
            guild_id="11",
            message_id="44",
            source="attachment",
            media_id=media_id,
        ),
        capture_id=uuid4(),
        content_type="image/gif",
        checksum="a" * 64,
        size_bytes=123,
    )


async def test_requeued_file_is_available_to_next_worker(session: AsyncSession) -> None:
    files = SQLAlchemyMediaFileDataMapper(session)
    upload = make_upload("321")

    async with session.begin():
        assert await files.reserve(upload) == MediaReservation.CREATED

    tokens: set[UUID] = set()
    for _ in range(10):
        async with session.begin():
            lease = await files.claim(timedelta(minutes=1))
            assert lease is not None
            assert lease.token not in tokens
            assert lease.attempts == 1
            tokens.add(lease.token)

        async with session.begin():
            assert await files.record_failure(
                lease,
                error_code="MediaIntegrityException",
                retry_after=None,
            )

        async with session.begin():
            assert await files.requeue(upload.reference.file_id)


async def test_locked_file_does_not_block_another_capture(
    session: AsyncSession,
) -> None:
    files = SQLAlchemyMediaFileDataMapper(session)
    uploads = (make_upload("321"), make_upload("322"))
    duration = timedelta(minutes=1)
    async with session.begin():
        for upload in uploads:
            assert await files.reserve(upload) == MediaReservation.CREATED

    async with (
        session.begin(),
        AsyncSession(session.bind) as worker,
        worker.begin(),
    ):
        other = SQLAlchemyMediaFileDataMapper(worker)
        first = await files.claim(duration)
        assert first is not None
        second = await other.claim(duration)
        assert second is not None
        assert {first.upload, second.upload} == set(uploads)
        assert await other.claim(duration) is None

from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from types_aiobotocore_s3.client import S3Client

from src.application.command.media.store_message_media.command import (
    StoreMessageMediaCommand,
)
from src.application.command.media.store_message_media.exception import (
    MediaFileConflictException,
    MediaNotAttachedException,
)
from src.application.command.media.store_message_media.handler import (
    StoreMessageMediaCommandHandler,
)
from src.application.command.message.observe_message_created.command import (
    ObserveMessageCreatedCommand,
)
from src.application.command.message.observe_message_created.handler import (
    ObserveMessageCreatedCommandHandler,
)
from src.application.command.message.observe_message_deleted.command import (
    ObserveMessageDeletedCommand,
)
from src.application.command.message.observe_message_deleted.handler import (
    ObserveMessageDeletedCommandHandler,
)
from src.application.ports.media_storage.port import MediaFile, MediaStorage
from src.application.ports.media_storage.reference import MediaReference
from src.domain.event.message import MessageCreatedDomainEvent
from src.infra.db.models.media_file import MediaFileModel
from tests.factories.events import make_event


@pytest.fixture
async def upload_command(
    scope: AsyncContainer, session: AsyncSession
) -> StoreMessageMediaCommand:
    created = await scope.get(ObserveMessageCreatedCommandHandler)
    now = datetime.now(UTC)
    async with session.begin():
        await created.handle(
            ObserveMessageCreatedCommand(
                observation_id=uuid4(),
                guild_id="11",
                channel_id="22",
                message_id="44",
                sent_at=now,
                observed_at=now,
                content=make_event(MessageCreatedDomainEvent).content,
            )
        )
    return StoreMessageMediaCommand(
        reference=MediaReference(
            guild_id="11",
            message_id="44",
            source="attachment",
            media_id="321",
        ),
        media=MediaFile(data=b"image", content_type="image/gif"),
    )


async def test_retry_upload_and_prevent_overwrite(
    scope: AsyncContainer,
    session: AsyncSession,
    media_bucket: str,
    upload_command: StoreMessageMediaCommand,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = await scope.get(StoreMessageMediaCommandHandler)
    storage = await scope.get(MediaStorage)
    client = await scope.get(S3Client)
    ref = upload_command.reference
    await client.create_bucket(Bucket=media_bucket)
    try:
        failed = AsyncMock(side_effect=RuntimeError("storage unavailable"))
        with monkeypatch.context() as patch:
            patch.setattr(storage, "upload", failed)
            with pytest.raises(RuntimeError, match="storage unavailable"):
                await handler.handle(upload_command)

        async with session.begin():
            assert await session.scalar(select(MediaFileModel.status)) == "PENDING"

        await handler.handle(upload_command)
        with monkeypatch.context() as patch:
            patch.setattr(storage, "upload", failed)
            await handler.handle(upload_command)
            with pytest.raises(MediaFileConflictException):
                await handler.handle(
                    replace(
                        upload_command,
                        media=replace(upload_command.media, data=b"other"),
                    )
                )
            failed.assert_awaited_once()

        assert await storage.download(ref.object_key) == upload_command.media
        async with session.begin():
            row = (await session.scalars(select(MediaFileModel))).one()
            assert row.file_id == ref.file_id
            assert row.status == "READY"
            assert row.checksum == sha256(upload_command.media.data).hexdigest()
            await session.execute(
                update(MediaFileModel).values(deleted_at=datetime.now(UTC))
            )

        with pytest.raises(MediaFileConflictException):
            await handler.handle(upload_command)
    finally:
        await storage.delete(ref.object_key)
        await client.delete_bucket(Bucket=media_bucket)


async def test_removed_attachment_cannot_be_confirmed(
    scope: AsyncContainer,
    session: AsyncSession,
    media_bucket: str,
    upload_command: StoreMessageMediaCommand,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    handler = await scope.get(StoreMessageMediaCommandHandler)
    delete = await scope.get(ObserveMessageDeletedCommandHandler)
    storage = await scope.get(MediaStorage)

    async def detach(key: str, media: MediaFile) -> None:
        assert not session.in_transaction()
        async with session.begin():
            await delete.handle(
                ObserveMessageDeletedCommand(
                    observation_id=uuid4(),
                    guild_id="11",
                    channel_id="22",
                    message_id="44",
                    observed_at=datetime.now(UTC),
                )
            )

    upload = AsyncMock(side_effect=detach)
    monkeypatch.setattr(storage, "upload", upload)
    with pytest.raises(MediaNotAttachedException):
        await handler.handle(
            replace(
                upload_command,
                reference=replace(upload_command.reference, guild_id="21"),
            )
        )
    upload.assert_not_awaited()

    with pytest.raises(MediaNotAttachedException):
        await handler.handle(upload_command)
    upload.assert_awaited_once()
    assert await session.scalar(select(MediaFileModel.status)) == "PENDING"

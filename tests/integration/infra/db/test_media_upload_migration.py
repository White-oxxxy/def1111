from datetime import timedelta
from importlib.resources import files
from uuid import uuid4

import pytest
from sqlalchemy import Table, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.media_storage.metadata import (
    MediaReservation,
    MediaUpload,
)
from src.application.ports.media_storage.reference import MediaReference
from src.infra.adapters.media_files.adapter import SQLAlchemyMediaFileDataMapper
from src.infra.db.models.media_file import MediaFileModel


@pytest.fixture
def database_tables() -> list[Table]:
    return []


async def test_existing_media_survives_migration(session: AsyncSession) -> None:
    reference = MediaReference(
        guild_id="11",
        message_id="44",
        source="attachment",
        media_id="321",
    )
    upload = MediaUpload(
        reference=reference,
        capture_id=uuid4(),
        content_type="image/gif",
        checksum="a" * 64,
        size_bytes=123,
    )
    async with session.begin():
        await session.execute(
            text(
                """CREATE TABLE media_files (
                    file_id UUID PRIMARY KEY, guild_id STRING NOT NULL,
                    object_key STRING UNIQUE NOT NULL, content_type STRING NOT NULL,
                    size_bytes INT8, checksum STRING, status STRING NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(), deleted_at TIMESTAMPTZ
                )"""
            )
        )
    async with session.begin():
        await session.execute(
            text(
                """INSERT INTO media_files
                    (file_id, guild_id, object_key, content_type, size_bytes, checksum, status)
                    VALUES (:file_id, '11', :key, 'image/gif', 123, :checksum, 'PENDING')"""
            ),
            {
                "file_id": reference.file_id,
                "key": reference.object_key,
                "checksum": upload.checksum,
            },
        )

    migration = (
        files("src.infra.db.migrations")
        .joinpath("legacy/003_media_uploads.sql")
        .read_text()
    )
    for statement in migration.split(";"):
        if statement.strip():
            async with session.begin():
                await session.execute(text(statement))

    mapper = SQLAlchemyMediaFileDataMapper(session)
    duration = timedelta(minutes=2)
    async with session.begin():
        assert await mapper.claim(duration) is None
        assert await session.scalar(select(MediaFileModel.checksum)) == upload.checksum
        assert await mapper.reserve(upload) == MediaReservation.CREATED

    async with session.begin():
        lease = await mapper.claim(duration)
        assert lease is not None
        assert lease.upload == upload
        assert lease.attempts == 1

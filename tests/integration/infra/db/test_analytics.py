from uuid import uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from types_aiobotocore_s3.client import S3Client

from src.application.ports.media_storage.port import MediaFile, MediaStorage
from src.application.ports.media_storage.reference import MediaReference
from src.domain.event.message import MessageCreatedDomainEvent
from src.infra.db.convertors.domain_event import DomainEventModelConvertor
from src.infra.db.convertors.event_store import AggregateStreamModelConvertor
from src.infra.db.convertors.media_file import MediaFileModelConvertor
from src.infra.db.convertors.projection import (
    InputProgressModelConvertor,
    ProjectionOffsetModelConvertor,
)
from src.infra.db.dto.media_file import MediaFileDTO
from src.infra.db.dto.projection import InputProgressDTO, ProjectionOffsetDTO
from src.infra.db.models.base import BaseModel
from tests.factories.events import make_event


async def persist[T: BaseModel](session: AsyncSession, model: T) -> T:
    session.add(model)
    await session.flush()
    identity = inspect(model).identity
    assert identity is not None
    session.expunge(model)
    stored = await session.get(type(model), identity)
    assert stored is not None

    return stored


async def test_analytics_schema(session: AsyncSession, database_schema: str) -> None:
    connection = await session.connection()
    tables = await connection.run_sync(
        lambda conn: inspect(conn).get_table_names(schema=database_schema)
    )
    assert set(tables) == {
        "aggregate_streams",
        "domain_events",
        "inbox",
        "outbox",
        "projection_offsets",
        "input_progress",
        "media_files",
    }


async def test_event_store_and_positions(
    session: AsyncSession, container: AsyncContainer
) -> None:
    event = make_event(MessageCreatedDomainEvent)
    streams = await container.get(AggregateStreamModelConvertor)
    events = await container.get(DomainEventModelConvertor)
    stream = streams.from_event(event)
    saved = await persist(session, stream)
    assert streams.from_orm(saved) == streams.from_orm(stream)

    stored = await persist(session, events.to_orm(event, observation_id=uuid4()))
    assert events.from_orm(stored) == event
    assert stored.recorded_at.tzinfo is not None

    offset = ProjectionOffsetDTO(
        projection="analytics",
        generation=1,
        aggregate_id=event.aggregate_id.value,
        last_version=event.aggregate_version.value,
        updated_at=event.created_at,
    )
    progress = InputProgressDTO(
        source_context="Collector",
        partition_key="observations-0",
        consumer="analytics",
        contiguous_position=123,
        source_as_of=event.observed_at,
        updated_at=event.created_at,
    )
    offsets = await container.get(ProjectionOffsetModelConvertor)
    inputs = await container.get(InputProgressModelConvertor)
    assert offsets.from_orm(await persist(session, offsets.to_orm(offset))) == offset
    assert inputs.from_orm(await persist(session, inputs.to_orm(progress))) == progress

    with pytest.raises(IntegrityError):
        await persist(
            session, streams.from_event(make_event(MessageCreatedDomainEvent))
        )


async def test_media_metadata_and_s3(
    session: AsyncSession, container: AsyncContainer, media_bucket: str
) -> None:
    event = make_event(MessageCreatedDomainEvent)
    reference = MediaReference(
        guild_id=event.guild_discord_id.value,
        message_id=event.message_discord_id.value,
        source="attachment",
        media_id="321",
    )
    client = await container.get(S3Client)
    storage = await container.get(MediaStorage)
    files = await container.get(MediaFileModelConvertor)
    media = MediaFile(data=b"image", content_type="image/gif")
    await client.create_bucket(Bucket=media_bucket)

    try:
        await storage.upload(reference.object_key, media)
        file = MediaFileDTO(
            guild_id=reference.guild_id,
            file_id=reference.file_id,
            object_key=reference.object_key,
            status="READY",
            size_bytes=len(media.data),
            content_type=media.content_type,
            created_at=event.created_at,
        )
        stored = await persist(session, files.to_orm(file))
        assert files.from_orm(stored) == file
        assert await storage.download(stored.object_key) == media

    finally:
        await storage.delete(reference.object_key)
        await client.delete_bucket(Bucket=media_bucket)

import logging
from dataclasses import dataclass

from sqlalchemy import and_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from src.application.ports.media_storage.metadata import (
    MediaFileDataMapper,
    MediaUpload,
    UploadState,
)
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.db.models.media_file import MediaFileModel

logger = logging.getLogger(__name__)


@dataclass
class SQLAlchemyMediaFileDataMapper(MediaFileDataMapper):
    _session: AsyncSession

    @staticmethod
    def _matches(upload: MediaUpload) -> ColumnElement[bool]:
        return and_(
            MediaFileModel.file_id == upload.reference.file_id,
            MediaFileModel.guild_id == upload.reference.guild_id,
            MediaFileModel.object_key == upload.reference.object_key,
            MediaFileModel.content_type == upload.content_type,
            MediaFileModel.size_bytes == upload.size_bytes,
            MediaFileModel.checksum == upload.checksum,
            MediaFileModel.deleted_at.is_(None),
        )

    async def reserve(self, upload: MediaUpload) -> UploadState:
        reference = upload.reference
        with LogContext(operation="media_files.reserve", file_id=reference.file_id):
            statement = (
                insert(MediaFileModel)
                .values(
                    file_id=reference.file_id,
                    guild_id=reference.guild_id,
                    object_key=reference.object_key,
                    content_type=upload.content_type,
                    size_bytes=upload.size_bytes,
                    checksum=upload.checksum,
                    status=UploadState.PENDING.value,
                )
                .on_conflict_do_nothing()
                .returning(MediaFileModel.status)
            )
            status = await self._session.scalar(statement)
            if status is None:
                status = await self._session.scalar(
                    select(MediaFileModel.status).where(self._matches(upload))
                )

            if status not in (UploadState.PENDING.value, UploadState.READY.value):
                return UploadState.CONFLICT

            logger.debug(
                msg="Media files: verified upload metadata",
                extra={
                    "file_id": reference.file_id,
                    "log_type": LogType.DEV,
                },
            )

            return UploadState(status)

    async def mark_ready(self, upload: MediaUpload) -> bool:
        with LogContext(
            operation="media_files.mark_ready",
            file_id=upload.reference.file_id,
        ):
            statement = (
                update(MediaFileModel)
                .where(
                    self._matches(upload),
                    MediaFileModel.status.in_(
                        (UploadState.PENDING.value, UploadState.READY.value)
                    ),
                )
                .values(status=UploadState.READY.value)
                .returning(MediaFileModel.file_id)
            )
            file_id = await self._session.scalar(statement)
            if file_id is None:
                return False

            logger.debug(
                msg="Media files: confirmed upload",
                extra={
                    "file_id": file_id,
                    "log_type": LogType.DEV,
                },
            )

            return True

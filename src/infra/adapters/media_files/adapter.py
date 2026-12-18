import logging
from asyncio import sleep
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import override
from uuid import UUID, uuid4

from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.elements import ColumnElement

from src.application.ports.media_storage.metadata import (
    MediaFileDataMapper,
    MediaReservation,
    MediaUpload,
    MediaUploadLease,
    UploadState,
)
from src.application.ports.media_storage.reference import MediaReference
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.db.models.media_file import MediaFileModel

logger = logging.getLogger(__name__)


@dataclass
class SQLAlchemyMediaFileDataMapper(MediaFileDataMapper):
    _session: AsyncSession

    @staticmethod
    def _matches(upload: MediaUpload) -> ColumnElement[bool]:
        reference = upload.reference

        return and_(
            MediaFileModel.file_id == reference.file_id,
            MediaFileModel.guild_id == reference.guild_id,
            MediaFileModel.object_key == reference.object_key,
            MediaFileModel.content_type == upload.content_type,
            MediaFileModel.size_bytes == upload.size_bytes,
            MediaFileModel.checksum == upload.checksum,
            MediaFileModel.deleted_at.is_(None),
        )

    @classmethod
    def _owns_lease(cls, lease: MediaUploadLease) -> ColumnElement[bool]:
        upload = lease.upload

        return and_(
            cls._matches(upload),
            MediaFileModel.capture_id == upload.capture_id,
            MediaFileModel.message_id == upload.reference.message_id,
            MediaFileModel.media_id == upload.reference.media_id,
            MediaFileModel.source == upload.reference.source,
            MediaFileModel.status == UploadState.PROCESSING,
            MediaFileModel.lease_token == lease.token,
            MediaFileModel.lease_until > func.now(),
        )

    @override
    async def reserve(self, upload: MediaUpload) -> MediaReservation:
        reference = upload.reference
        with LogContext(operation="media_files.reserve", file_id=reference.file_id):
            statement = (
                insert(MediaFileModel)
                .values(
                    file_id=reference.file_id,
                    capture_id=upload.capture_id,
                    guild_id=reference.guild_id,
                    message_id=reference.message_id,
                    source=reference.source,
                    media_id=reference.media_id,
                    object_key=reference.object_key,
                    content_type=upload.content_type,
                    size_bytes=upload.size_bytes,
                    checksum=upload.checksum,
                    status=UploadState.PENDING,
                    next_attempt_at=func.now(),
                )
                .on_conflict_do_nothing()
                .returning(MediaFileModel.file_id)
            )

            if await self._session.scalar(statement) is not None:
                return MediaReservation.CREATED

            row = await self._session.scalar(
                select(MediaFileModel)
                .where(self._matches(upload))
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if row is None:
                return MediaReservation.CONFLICT

            if row.capture_id is None:
                return await self._attach_capture(row, upload)

            if (
                row.capture_id != upload.capture_id
                or row.message_id != reference.message_id
                or row.source != reference.source
                or row.media_id != reference.media_id
            ):
                return MediaReservation.CONFLICT

            if row.status == UploadState.READY:
                return MediaReservation.READY

            return MediaReservation.UNCHANGED

    async def _attach_capture(
        self,
        row: MediaFileModel,
        upload: MediaUpload,
    ) -> MediaReservation:
        existing = await self._session.scalar(
            select(MediaFileModel.file_id).where(
                MediaFileModel.capture_id == upload.capture_id
            )
        )
        if existing is not None or row.status not in (
            UploadState.PENDING,
            UploadState.READY,
        ):
            return MediaReservation.CONFLICT

        row.capture_id = upload.capture_id
        row.message_id = upload.reference.message_id
        row.source = upload.reference.source
        row.media_id = upload.reference.media_id
        row.status = UploadState.PENDING
        row.next_attempt_at = func.now()
        await self._session.flush()

        return MediaReservation.CREATED

    @staticmethod
    def _upload(row: MediaFileModel) -> MediaUpload | None:
        if (
            row.capture_id is None
            or row.message_id is None
            or row.media_id is None
            or row.source is None
            or row.checksum is None
            or row.size_bytes is None
        ):
            return None

        reference = MediaReference(
            guild_id=row.guild_id,
            message_id=row.message_id,
            source=row.source,
            media_id=row.media_id,
        )
        if reference.file_id != row.file_id or reference.object_key != row.object_key:
            return None

        return MediaUpload(
            capture_id=row.capture_id,
            reference=reference,
            content_type=row.content_type,
            size_bytes=row.size_bytes,
            checksum=row.checksum,
        )

    async def _lock_available(
        self,
        status: UploadState,
        deadline: InstrumentedAttribute[datetime | None],
    ) -> MediaFileModel | None:
        available = and_(
            MediaFileModel.status == status,
            deadline <= func.now(),
        )
        candidates = (
            select(MediaFileModel.file_id)
            .where(available)
            .order_by(deadline, MediaFileModel.file_id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )

        while (file_id := await self._session.scalar(candidates)) is not None:
            statement = (
                select(MediaFileModel)
                .where(
                    MediaFileModel.file_id == file_id,
                    MediaFileModel.deleted_at.is_(None),
                    MediaFileModel.capture_id.is_not(None),
                    available,
                )
                .with_for_update(skip_locked=True)
                .execution_options(populate_existing=True)
            )
            row = await self._session.scalar(statement)
            if row is not None:
                return row

            candidates = candidates.where(MediaFileModel.file_id != file_id)

        return None

    async def _next_available(self) -> MediaFileModel | None:
        queues = (
            (UploadState.PROCESSING, MediaFileModel.lease_until),
            (UploadState.PENDING, MediaFileModel.next_attempt_at),
        )

        for delay in (0, 0.01, 0.05):
            if delay:
                await sleep(delay)

            for status, deadline in queues:
                row = await self._lock_available(status, deadline)
                if row is not None:
                    return row

        return None

    @override
    async def claim(self, duration: timedelta) -> MediaUploadLease | None:
        with LogContext(operation="media_files.claim"):
            row = await self._next_available()
            if row is None:
                return None

            upload = self._upload(row)
            if upload is None:
                row.status = UploadState.FAILED
                row.lease_until = None
                row.lease_token = None
                row.next_attempt_at = None
                row.last_error_code = "INVALID_CAPTURE"
                await self._session.flush()
                logger.error(
                    msg="Media files: invalid capture metadata",
                    extra={
                        "file_id": row.file_id,
                        "log_type": LogType.DEV,
                    },
                )

                return None

            row.status = UploadState.PROCESSING
            row.attempts += 1
            row.next_attempt_at = None
            row.lease_until = func.now() + duration
            token = uuid4()
            row.lease_token = token
            await self._session.flush()
            logger.debug(
                msg="Media files: claimed upload",
                extra={
                    "file_id": row.file_id,
                    "log_type": LogType.DEV,
                },
            )

            return MediaUploadLease(
                upload=upload,
                token=token,
                attempts=row.attempts,
            )

    @override
    async def mark_ready(self, lease: MediaUploadLease) -> bool:
        with LogContext(
            operation="media_files.mark_ready",
            file_id=lease.upload.reference.file_id,
        ):
            statement = (
                update(MediaFileModel)
                .where(self._owns_lease(lease))
                .values(
                    status=UploadState.READY,
                    lease_until=None,
                    lease_token=None,
                    last_error_code=None,
                )
                .returning(MediaFileModel.file_id)
            )

            return await self._session.scalar(statement) is not None

    @override
    async def record_failure(
        self,
        lease: MediaUploadLease,
        *,
        error_code: str,
        retry_after: timedelta | None,
    ) -> bool:
        with LogContext(
            operation="media_files.record_failure",
            file_id=lease.upload.reference.file_id,
        ):
            retry = retry_after is not None
            statement = (
                update(MediaFileModel)
                .where(self._owns_lease(lease))
                .values(
                    status=UploadState.PENDING if retry else UploadState.FAILED,
                    next_attempt_at=func.now() + retry_after if retry else None,
                    lease_until=None,
                    lease_token=None,
                    last_error_code=error_code,
                )
                .returning(MediaFileModel.file_id)
            )

            return await self._session.scalar(statement) is not None

    @override
    async def requeue(self, file_id: UUID) -> bool:
        with LogContext(operation="media_files.requeue", file_id=file_id):
            statement = (
                update(MediaFileModel)
                .where(
                    MediaFileModel.file_id == file_id,
                    MediaFileModel.status == UploadState.FAILED,
                    MediaFileModel.deleted_at.is_(None),
                    MediaFileModel.capture_id.is_not(None),
                )
                .values(
                    status=UploadState.PENDING,
                    attempts=0,
                    next_attempt_at=func.now(),
                    last_error_code=None,
                )
                .returning(MediaFileModel.file_id)
            )

            return await self._session.scalar(statement) is not None

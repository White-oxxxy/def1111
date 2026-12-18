import logging
from asyncio import timeout
from dataclasses import dataclass
from datetime import timedelta

from src.application.ports.event_bus import EventBus
from src.application.ports.media_source.exception import (
    MediaSourceConflictException,
    MediaSourceException,
)
from src.application.ports.media_source.port import MediaSource
from src.application.ports.media_storage.exception import (
    MediaAlreadyExistsException,
    MediaStorageException,
)
from src.application.ports.media_storage.metadata import (
    MediaFileDataMapper,
    MediaUpload,
    MediaUploadLease,
    UploadState,
)
from src.application.ports.media_storage.port import MediaFileMetadata, MediaStorage
from src.application.ports.transactional_manager import TransactionalManager
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.adapters.media_files.exception import MediaIntegrityException
from src.infra.adapters.media_files.retry import MediaUploadRetryPolicy
from src.infra.adapters.media_files.settings import MediaUploadSettings

logger = logging.getLogger(__name__)


@dataclass(
    slots=True,
    kw_only=True,
)
class MediaUploadProcessor:
    _media_files: MediaFileDataMapper
    _media_source: MediaSource
    _media_storage: MediaStorage
    _transactional_manager: TransactionalManager
    _event_bus: EventBus
    _settings: MediaUploadSettings

    async def process_next(self) -> UploadState | None:
        duration = timedelta(seconds=self._settings.lease_seconds)
        async with self._transactional_manager.transaction():
            lease = await self._media_files.claim(duration)

        if lease is None:
            return None

        upload = lease.upload
        with LogContext(
            operation="media_upload.process_next",
            file_id=upload.reference.file_id,
            aggregate_id=upload.capture_id,
        ):
            try:
                async with timeout(self._settings.lease_seconds - 1):
                    await self._copy(upload)

            except (MediaSourceConflictException, MediaIntegrityException) as err:
                return await self._failure(lease, err, retry_after=None)

            except (MediaSourceException, MediaStorageException, TimeoutError) as err:
                return await self._failure(
                    lease,
                    err,
                    retry_after=MediaUploadRetryPolicy.retry_delay(
                        self._settings, lease.attempts
                    ),
                )

            async with self._transactional_manager.transaction():
                if not await self._media_files.mark_ready(lease):
                    self._log_lost_lease()

                    return None

                await self._event_bus.publish_media_stored(upload)

            logger.info(
                msg="Media upload: verified file and queued confirmation",
                extra={
                    "file_id": upload.reference.file_id,
                    "log_type": LogType.DEV,
                },
            )

            return UploadState.READY

    async def _copy(self, upload: MediaUpload) -> None:
        key = upload.reference.object_key
        expected = MediaFileMetadata(
            content_type=upload.content_type,
            size_bytes=upload.size_bytes,
            checksum=upload.checksum,
        )
        stored = await self._media_storage.inspect(key)
        if stored is None:
            media = await self._media_source.download(
                upload.capture_id,
                size_bytes=upload.size_bytes,
            )
            if media.metadata != expected:
                raise MediaSourceConflictException()

            try:
                await self._media_storage.upload(key=key, media=media)

            except MediaAlreadyExistsException:
                logger.debug(
                    msg="Media upload: checking concurrent write",
                    extra={
                        "file_id": upload.reference.file_id,
                        "log_type": LogType.DEV,
                    },
                )

            stored = await self._media_storage.inspect(key)
            if stored is None:
                raise MediaStorageException()

        if stored != expected:
            raise MediaIntegrityException()

    async def _failure(
        self,
        lease: MediaUploadLease,
        error: Exception,
        *,
        retry_after: timedelta | None,
    ) -> UploadState | None:
        async with self._transactional_manager.transaction():
            updated = await self._media_files.record_failure(
                lease,
                error_code=type(error).__name__,
                retry_after=retry_after,
            )

        if not updated:
            self._log_lost_lease()

            return None

        state = UploadState.FAILED if retry_after is None else UploadState.PENDING
        logger.log(
            level=logging.ERROR if state == UploadState.FAILED else logging.WARNING,
            msg="Media upload: attempt failed",
            extra={
                "error_type": type(error).__name__,
                "file_id": lease.upload.reference.file_id,
                "outcome": state.value,
                "log_type": LogType.DEV,
            },
        )

        return state

    @staticmethod
    def _log_lost_lease() -> None:
        logger.warning(
            msg="Media upload: lease no longer valid",
            extra={
                "log_type": LogType.DEV,
            },
        )

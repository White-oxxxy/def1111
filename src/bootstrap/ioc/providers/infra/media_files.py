import os

from dishka import Provider, Scope, provide

from src.application.ports.media_storage.metadata import MediaFileDataMapper
from src.infra.adapters.media_files.adapter import SQLAlchemyMediaFileDataMapper
from src.infra.adapters.media_files.exception import InvalidMediaUploadSettingsException
from src.infra.adapters.media_files.handler import MediaStagedHandler
from src.infra.adapters.media_files.processor import MediaUploadProcessor
from src.infra.adapters.media_files.settings import MediaUploadSettings


class MediaFilesProvider(Provider):
    @provide(scope=Scope.APP)
    def settings(self) -> MediaUploadSettings:
        try:
            return MediaUploadSettings(
                lease_seconds=int(os.getenv("MEDIA_UPLOAD_LEASE_SECONDS", "120")),
                max_attempts=int(os.getenv("MEDIA_UPLOAD_MAX_ATTEMPTS", "6")),
                retry_seconds=int(os.getenv("MEDIA_UPLOAD_RETRY_SECONDS", "5")),
                max_retry_seconds=int(
                    os.getenv("MEDIA_UPLOAD_MAX_RETRY_SECONDS", "1800")
                ),
            )

        except ValueError as err:
            raise InvalidMediaUploadSettingsException() from err

    media_staged = provide(MediaStagedHandler, scope=Scope.REQUEST)
    media_upload = provide(MediaUploadProcessor, scope=Scope.REQUEST)
    media_files = provide(
        SQLAlchemyMediaFileDataMapper,
        provides=MediaFileDataMapper,
        scope=Scope.REQUEST,
    )

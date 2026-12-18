from src.infra.adapters.media_files.exception import InvalidMediaUploadSettingsException
from src.infra.adapters.media_files.settings import MediaUploadSettings


class MediaUploadConfigValidator:
    @staticmethod
    def validate(settings: MediaUploadSettings) -> None:
        if (
            settings.lease_seconds < 2
            or settings.max_attempts < 1
            or settings.retry_seconds < 1
            or settings.max_retry_seconds < settings.retry_seconds
        ):
            raise InvalidMediaUploadSettingsException()

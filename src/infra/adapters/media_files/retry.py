from datetime import timedelta
from random import uniform

from src.infra.adapters.media_files.settings import MediaUploadSettings


class MediaUploadRetryPolicy:
    @staticmethod
    def retry_delay(settings: MediaUploadSettings, attempts: int) -> timedelta | None:
        if attempts >= settings.max_attempts:
            return None

        seconds = min(
            settings.retry_seconds * 2 ** (attempts - 1), settings.max_retry_seconds
        )

        return timedelta(seconds=uniform(seconds / 2, seconds))

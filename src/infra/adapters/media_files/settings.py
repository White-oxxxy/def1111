from dataclasses import dataclass
from datetime import timedelta
from random import uniform

from src.infra.adapters.media_files.exception import InvalidMediaUploadSettingsException


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MediaUploadSettings:
    lease_seconds: int = 120
    max_attempts: int = 6
    retry_seconds: int = 5
    max_retry_seconds: int = 1800

    def __post_init__(self) -> None:
        if (
            self.lease_seconds < 2
            or self.max_attempts < 1
            or self.retry_seconds < 1
            or self.max_retry_seconds < self.retry_seconds
        ):
            raise InvalidMediaUploadSettingsException()

    def retry_delay(self, attempts: int) -> timedelta | None:
        if attempts >= self.max_attempts:
            return None

        seconds = min(self.retry_seconds * 2 ** (attempts - 1), self.max_retry_seconds)

        return timedelta(seconds=uniform(seconds / 2, seconds))

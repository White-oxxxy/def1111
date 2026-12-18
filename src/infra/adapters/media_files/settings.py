from dataclasses import dataclass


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

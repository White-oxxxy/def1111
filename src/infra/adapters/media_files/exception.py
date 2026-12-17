from dataclasses import dataclass

from src.infra.adapters.exception import InfraAdaptersException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaUploadException(InfraAdaptersException):
    @property
    def message(self) -> str:
        return "Media upload failed"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidMediaUploadSettingsException(MediaUploadException):
    @property
    def message(self) -> str:
        return "Invalid media upload settings"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class MediaIntegrityException(MediaUploadException):
    @property
    def message(self) -> str:
        return "Media object does not match the capture"

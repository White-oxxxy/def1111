from dataclasses import dataclass

from src.application.ports.media_storage.exception import MediaStorageException
from src.infra.adapters.exception import InfraAdaptersException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class S3Exception(MediaStorageException, InfraAdaptersException):
    @property
    def message(self) -> str:
        return "S3 operation failed"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class S3ConfigurationException(S3Exception):
    @property
    def message(self) -> str:
        return "Invalid S3 configuration"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InvalidS3UrlLifetimeException(S3Exception):
    @property
    def message(self) -> str:
        return "URL lifetime must be between 1 and 604800 seconds"

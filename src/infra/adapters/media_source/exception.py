from dataclasses import dataclass

from src.application.ports.media_source.exception import MediaSourceException
from src.infra.adapters.exception import InfraAdaptersException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class CollectorMediaException(MediaSourceException, InfraAdaptersException):
    @property
    def message(self) -> str:
        return "Cannot obtain media from Collector"


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class CollectorMediaConfigurationException(CollectorMediaException):
    @property
    def message(self) -> str:
        return "Invalid Collector media endpoint"

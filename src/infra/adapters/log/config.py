import logging
import os
from dataclasses import dataclass

from src.infra.adapters.log.exception import LoggingConfigurationException


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class LoggingConfig:
    level: str = "INFO"
    format: str = "json"

    def __post_init__(self) -> None:
        if self.level not in logging.getLevelNamesMapping():
            raise LoggingConfigurationException()

        if self.format not in ("json", "console"):
            raise LoggingConfigurationException()

    @classmethod
    def from_env(cls) -> LoggingConfig:
        return cls(
            level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
            format=os.getenv("LOG_FORMAT", "json").strip().lower(),
        )

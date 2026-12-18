from dataclasses import dataclass, field

from httpx2 import URL, InvalidURL

from src.infra.adapters.media_source.exception import (
    CollectorMediaConfigurationException,
)
from src.infra.config_loader import env_secret


@dataclass(frozen=True, slots=True, kw_only=True)
class CollectorMediaSettings:
    url: str
    token: str | None = field(
        init=False, repr=False, default_factory=env_secret("COLLECTOR_MEDIA_TOKEN")
    )

    def __post_init__(self) -> None:
        try:
            url = URL(self.url)
        except InvalidURL:
            raise CollectorMediaConfigurationException() from None

        if (
            url.scheme not in ("http", "https")
            or not url.host
            or url.userinfo
            or url.query
            or url.fragment
        ):
            raise CollectorMediaConfigurationException()

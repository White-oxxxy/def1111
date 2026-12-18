from httpx2 import URL, InvalidURL

from src.infra.adapters.media_source.exception import (
    CollectorMediaConfigurationException,
)
from src.infra.adapters.media_source.settings import CollectorMediaSettings


class CollectorMediaConfigValidator:
    @staticmethod
    def validate(settings: CollectorMediaSettings) -> None:
        try:
            url = URL(settings.url)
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
        if settings.timeout_seconds <= 0:
            raise CollectorMediaConfigurationException()

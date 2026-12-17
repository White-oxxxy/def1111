import os
from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from httpx2 import URL, AsyncClient, InvalidURL

from src.application.ports.media_source.port import MediaSource
from src.infra.adapters.media_source.adapter import CollectorMediaSourceAdapter
from src.infra.adapters.media_source.exception import (
    CollectorMediaConfigurationException,
)


class MediaSourceProvider(Provider):
    @provide(scope=Scope.APP)
    async def media_source(self) -> AsyncIterator[MediaSource]:
        try:
            url = URL(os.getenv("COLLECTOR_MEDIA_URL", ""))

        except InvalidURL as err:
            raise CollectorMediaConfigurationException() from err

        if (
            url.scheme not in ("http", "https")
            or not url.host
            or url.query
            or url.fragment
        ):
            raise CollectorMediaConfigurationException()

        token = os.getenv("COLLECTOR_MEDIA_TOKEN")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with AsyncClient(
            base_url=url,
            headers=headers,
            follow_redirects=False,
            trust_env=False,
            timeout=30,
        ) as client:
            yield CollectorMediaSourceAdapter(client)

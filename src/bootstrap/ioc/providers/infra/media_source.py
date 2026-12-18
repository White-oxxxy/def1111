from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from httpx2 import AsyncClient

from src.application.ports.media_source.port import MediaSource
from src.infra.adapters.media_source.adapter import CollectorMediaSourceAdapter
from src.infra.adapters.media_source.settings import CollectorMediaSettings


class MediaSourceProvider(Provider):
    @provide(scope=Scope.APP)
    async def media_source(
        self,
        settings: CollectorMediaSettings,
    ) -> AsyncIterator[MediaSource]:
        headers = (
            {"Authorization": f"Bearer {settings.token}"} if settings.token else {}
        )
        async with AsyncClient(
            base_url=settings.url,
            headers=headers,
            follow_redirects=settings.follow_redirects,
            trust_env=settings.trust_env,
            timeout=settings.timeout_seconds,
        ) as client:
            yield CollectorMediaSourceAdapter(client)

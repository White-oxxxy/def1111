from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from httpx2 import AsyncClient

from src.application.ports.media_source.port import MediaSource
from src.infra.adapters.media_source.adapter import CollectorMediaSourceAdapter
from src.infra.adapters.media_source.factory import CollectorMediaClientFactory


class MediaSourceProvider(Provider):
    factory = provide(CollectorMediaClientFactory, scope=Scope.APP)

    @provide(scope=Scope.APP)
    async def client(
        self, factory: CollectorMediaClientFactory
    ) -> AsyncIterator[AsyncClient]:
        async with factory.create() as client:
            yield client

    media_source = provide(
        CollectorMediaSourceAdapter,
        provides=MediaSource,
        scope=Scope.APP,
    )

from collections.abc import AsyncIterator

from botocore.exceptions import BotoCoreError
from dishka import Provider, Scope, provide
from types_aiobotocore_s3.client import S3Client

from src.application.ports.media_storage.port import MediaStorage
from src.infra.adapters.s3.adapter import S3MediaStorageAdapter
from src.infra.adapters.s3.exception import S3ConfigurationException
from src.infra.adapters.s3.factory import S3ClientFactory


class S3Provider(Provider):
    factory = provide(S3ClientFactory, scope=Scope.APP)

    @provide(scope=Scope.APP)
    async def client(self, factory: S3ClientFactory) -> AsyncIterator[S3Client]:
        try:
            async with factory.create() as client:
                yield client
        except (BotoCoreError, ValueError) as err:
            raise S3ConfigurationException() from err

    media_storage = provide(
        S3MediaStorageAdapter,
        provides=MediaStorage,
        scope=Scope.APP,
    )

import os
from collections.abc import AsyncIterator
from typing import cast

from aiobotocore.config import AioConfig
from aiobotocore.session import get_session
from botocore.exceptions import BotoCoreError
from dishka import Provider, Scope, provide
from types_aiobotocore_s3.client import S3Client

from src.application.ports.media_storage.port import MediaStorage
from src.infra.adapters.s3.adapter import S3MediaStorageAdapter
from src.infra.adapters.s3.exception import S3ConfigurationException
from src.infra.adapters.s3.settings import S3Settings


class S3Provider(Provider):
    @provide(scope=Scope.APP)
    def settings(self) -> S3Settings:
        return S3Settings(
            bucket=os.getenv("S3_BUCKET", ""),
            endpoint_url=os.getenv("S3_ENDPOINT_URL") or None,
        )

    @provide(scope=Scope.APP)
    async def client(self, settings: S3Settings) -> AsyncIterator[S3Client]:
        session = get_session()

        try:
            async with session.create_client(
                "s3",
                endpoint_url=settings.endpoint_url,
                config=AioConfig(signature_version="s3v4"),
            ) as client:
                yield cast(S3Client, client)

        except (BotoCoreError, ValueError) as err:
            raise S3ConfigurationException() from err

    media_storage = provide(
        S3MediaStorageAdapter,
        provides=MediaStorage,
        scope=Scope.APP,
    )

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import cast

from aiobotocore.config import AioConfig
from aiobotocore.session import get_session
from types_aiobotocore_s3.client import S3Client

from src.infra.adapters.s3.settings import S3Settings


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class S3ClientFactory:
    _settings: S3Settings

    def create(self) -> AbstractAsyncContextManager[S3Client]:
        settings = self._settings
        client = get_session().create_client(
            "s3",
            endpoint_url=settings.endpoint_url,
            region_name=settings.region,
            config=AioConfig(signature_version=settings.signature_version),
        )
        return cast(AbstractAsyncContextManager[S3Client], client)

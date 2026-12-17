import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from hashlib import sha256
from typing import override

from aiohttp import ClientError as HttpClientError
from botocore.exceptions import BotoCoreError, ClientError
from types_aiobotocore_s3.client import S3Client

from src.application.ports.media_storage.exception import (
    MediaAlreadyExistsException,
    MediaNotFoundException,
)
from src.application.ports.media_storage.port import (
    MediaFile,
    MediaFileMetadata,
    MediaStorage,
)
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.adapters.s3.exception import InvalidS3UrlLifetimeException, S3Exception
from src.infra.adapters.s3.settings import S3Settings

logger = logging.getLogger(__name__)


@dataclass
class S3MediaStorageAdapter(MediaStorage):
    _client: S3Client
    _settings: S3Settings

    @asynccontextmanager
    async def _operation(self, operation: str, key: str) -> AsyncIterator[None]:
        extra = {
            "operation": operation,
            "object_key": key,
            "log_type": LogType.DEV,
        }

        with LogContext(operation=operation):
            try:
                yield

            except (ClientError, BotoCoreError, HttpClientError, OSError) as err:
                code = type(err).__name__

                if isinstance(err, ClientError):
                    code = err.response.get("Error", {}).get("Code", code)

                if operation == "upload" and code in ("PreconditionFailed", "412"):
                    raise MediaAlreadyExistsException() from err

                logger.error(
                    msg="S3: media operation failed",
                    extra={
                        **extra,
                        "error_code": code,
                    },
                )

                if operation == "download" and code == "NoSuchKey":
                    raise MediaNotFoundException() from err

                raise S3Exception() from err

            else:
                logger.debug(
                    msg="S3: media operation completed",
                    extra=extra,
                )

    @override
    async def inspect(self, key: str) -> MediaFileMetadata | None:
        async with self._operation("inspect", key):
            try:
                response = await self._client.get_object(
                    Bucket=self._settings.bucket,
                    Key=key,
                )

            except ClientError as err:
                if err.response.get("Error", {}).get("Code") == "NoSuchKey":
                    return None

                raise

            digest = sha256()
            size = 0
            async with response["Body"] as body:
                while chunk := await body.read(1024 * 1024):
                    size += len(chunk)
                    digest.update(chunk)

            return MediaFileMetadata(
                content_type=response.get("ContentType", "application/octet-stream"),
                size_bytes=size,
                checksum=digest.hexdigest(),
            )

    @override
    async def upload(
        self,
        key: str,
        media: MediaFile,
    ) -> None:
        async with self._operation("upload", key):
            await self._client.put_object(
                Bucket=self._settings.bucket,
                Key=key,
                Body=media.data,
                ContentType=media.content_type,
                IfNoneMatch="*",
            )

    @override
    async def download(self, key: str) -> MediaFile:
        async with self._operation("download", key):
            response = await self._client.get_object(
                Bucket=self._settings.bucket,
                Key=key,
            )

            async with response["Body"] as body:
                data = await body.read()

            return MediaFile(
                data=data,
                content_type=response.get("ContentType", "application/octet-stream"),
            )

    @override
    async def delete(self, key: str) -> None:
        async with self._operation("delete", key):
            await self._client.delete_object(
                Bucket=self._settings.bucket,
                Key=key,
            )

    @override
    async def get_download_url(
        self,
        key: str,
        *,
        expires_in: int,
    ) -> str:
        if type(expires_in) is not int or not 1 <= expires_in <= 604_800:
            raise InvalidS3UrlLifetimeException()

        async with self._operation("get_download_url", key):
            return await self._client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self._settings.bucket,
                    "Key": key,
                },
                ExpiresIn=expires_in,
            )

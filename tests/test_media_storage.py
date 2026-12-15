import os
from asyncio import CancelledError
from functools import cached_property
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

from botocore.exceptions import ClientError, EndpointConnectionError

from src.application.ports.media_storage.exception import (
    MediaNotFoundException,
    MediaStorageException,
)
from src.application.ports.media_storage.port import MediaFile, MediaStorage
from src.bootstrap.ioc.container import create_container
from src.infra.adapters.s3.adapter import S3MediaStorageAdapter
from src.infra.adapters.s3.exception import (
    InvalidS3UrlLifetimeException,
    S3ConfigurationException,
    S3Exception,
)
from src.infra.adapters.s3.settings import S3Settings


class MediaStorageTests(IsolatedAsyncioTestCase):
    key: str = "guilds/123/messages/456/image.png"
    media: MediaFile = MediaFile(data=b"private content", content_type="image/png")

    @cached_property
    def client(self) -> AsyncMock:
        return AsyncMock()

    @cached_property
    def storage(self) -> MediaStorage:
        return S3MediaStorageAdapter(self.client, S3Settings(bucket="media"))

    async def test_upload_and_delete(self) -> None:
        with self.assertLogs(S3MediaStorageAdapter.__module__, level="DEBUG") as logs:
            await self.storage.upload(self.key, self.media)
            await self.storage.delete(self.key)

        self.client.put_object.assert_awaited_once_with(
            Bucket="media",
            Key=self.key,
            Body=self.media.data,
            ContentType=self.media.content_type,
        )
        self.client.delete_object.assert_awaited_once_with(Bucket="media", Key=self.key)
        self.assertNotIn("private content", str(vars(logs.records[0])))

    async def test_download_closes_body(self) -> None:
        body = AsyncMock()
        body.__aenter__.return_value = body
        body.read.return_value = self.media.data
        self.client.get_object.return_value = {
            "Body": body,
            "ContentType": self.media.content_type,
        }

        self.assertEqual(await self.storage.download(self.key), self.media)
        self.client.get_object.assert_awaited_once_with(Bucket="media", Key=self.key)
        body.__aexit__.assert_awaited_once()

    async def test_cancelled_download_closes_body(self) -> None:
        body = AsyncMock()
        body.__aenter__.return_value = body
        body.read.side_effect = CancelledError()
        self.client.get_object.return_value = {"Body": body}

        with self.assertRaises(CancelledError):
            _ = await self.storage.download(self.key)

        body.__aexit__.assert_awaited_once()

    async def test_download_errors(self) -> None:
        for code, exception in (
            ("NoSuchKey", MediaNotFoundException),
            ("AccessDenied", S3Exception),
            ("NoSuchBucket", S3Exception),
        ):
            cause = ClientError(
                {"Error": {"Code": code, "Message": "private value"}}, "GetObject"
            )
            self.client.get_object.side_effect = cause

            with (
                self.subTest(code=code),
                self.assertLogs(
                    S3MediaStorageAdapter.__module__, level="ERROR"
                ) as logs,
                self.assertRaises(exception) as caught,
            ):
                _ = await self.storage.download(self.key)

            self.assertIs(caught.exception.__cause__, cause)
            self.assertIsInstance(caught.exception, MediaStorageException)
            self.assertNotIn("private value", str(vars(logs.records[0])))

    async def test_endpoint_failure(self) -> None:
        self.client.put_object.side_effect = EndpointConnectionError(
            endpoint_url="https://example.org"
        )

        with (
            self.assertLogs(S3MediaStorageAdapter.__module__, level="ERROR"),
            self.assertRaises(MediaStorageException),
        ):
            await self.storage.upload(self.key, self.media)

    async def test_missing_bucket(self) -> None:
        container = create_container()
        self.addAsyncCleanup(container.close)

        with (
            patch.dict(os.environ, {"S3_BUCKET": ""}),
            self.assertRaises(S3ConfigurationException),
        ):
            _ = await container.get(MediaStorage)

    async def test_invalid_url_lifetime(self) -> None:
        for seconds in (0, 604_801):
            with (
                self.subTest(seconds=seconds),
                self.assertRaises(InvalidS3UrlLifetimeException),
            ):
                _ = await self.storage.get_download_url(self.key, expires_in=seconds)

        self.client.generate_presigned_url.assert_not_awaited()

    async def test_signed_download_url(self) -> None:
        settings = {
            "S3_BUCKET": "media",
            "S3_ENDPOINT_URL": "https://storage.example.org",
            "AWS_DEFAULT_REGION": "us-east-1",
            "AWS_ACCESS_KEY_ID": "test",
            "AWS_SECRET_ACCESS_KEY": "test",
        }

        with patch.dict(os.environ, settings, clear=True):
            container = create_container()
            self.addAsyncCleanup(container.close)
            storage = await container.get(MediaStorage)
            self.assertIs(storage, await container.get(MediaStorage))

            with self.assertLogs(
                S3MediaStorageAdapter.__module__, level="DEBUG"
            ) as logs:
                url = await storage.get_download_url(self.key, expires_in=300)

        parts = urlsplit(url)
        params = parse_qs(parts.query)
        self.assertEqual(parts.hostname, "storage.example.org")
        self.assertEqual(parts.path, f"/media/{self.key}")
        self.assertEqual(params["X-Amz-Expires"], ["300"])
        self.assertIn("X-Amz-Signature", params)
        self.assertNotIn(url, str(vars(logs.records[0])))

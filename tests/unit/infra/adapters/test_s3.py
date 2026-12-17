from asyncio import CancelledError
from unittest.mock import AsyncMock

import pytest
from botocore.exceptions import ClientError, EndpointConnectionError

from src.application.ports.media_storage.exception import (
    MediaNotFoundException,
    MediaStorageException,
)
from src.application.ports.media_storage.port import MediaFile, MediaStorage
from src.infra.adapters.s3.adapter import S3MediaStorageAdapter
from src.infra.adapters.s3.exception import InvalidS3UrlLifetimeException, S3Exception
from src.infra.adapters.s3.settings import S3Settings

KEY = "guilds/123/messages/456/image.png"
MEDIA = MediaFile(data=b"private content", content_type="image/png")


async def test_upload_and_delete(
    client: AsyncMock, storage: MediaStorage, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level("DEBUG", logger=S3MediaStorageAdapter.__module__):
        await storage.upload(KEY, MEDIA)
        await storage.delete(KEY)
    client.put_object.assert_awaited_once_with(
        Bucket="media",
        Key=KEY,
        Body=MEDIA.data,
        ContentType=MEDIA.content_type,
        IfNoneMatch="*",
    )
    client.delete_object.assert_awaited_once_with(Bucket="media", Key=KEY)
    assert "private content" not in str(vars(caplog.records[0]))


async def test_download_closes_body(client: AsyncMock, storage: MediaStorage) -> None:
    body = AsyncMock()
    body.__aenter__.return_value = body
    body.read.return_value = MEDIA.data
    client.get_object.return_value = {"Body": body, "ContentType": MEDIA.content_type}
    assert await storage.download(KEY) == MEDIA
    client.get_object.assert_awaited_once_with(Bucket="media", Key=KEY)
    body.__aexit__.assert_awaited_once()


async def test_cancelled_download_closes_body(
    client: AsyncMock, storage: MediaStorage
) -> None:
    body = AsyncMock()
    body.__aenter__.return_value = body
    body.read.side_effect = CancelledError()
    client.get_object.return_value = {"Body": body}

    with pytest.raises(CancelledError):
        _ = await storage.download(KEY)
    body.__aexit__.assert_awaited_once()


@pytest.mark.parametrize(
    ("code", "exception"),
    [
        ("NoSuchKey", MediaNotFoundException),
        ("AccessDenied", S3Exception),
        ("NoSuchBucket", S3Exception),
    ],
)
async def test_download_errors(
    code: str,
    exception: type[MediaStorageException],
    client: AsyncMock,
    storage: MediaStorage,
    caplog: pytest.LogCaptureFixture,
) -> None:
    cause = ClientError(
        {"Error": {"Code": code, "Message": "private value"}}, "GetObject"
    )
    client.get_object.side_effect = cause
    with (
        caplog.at_level("ERROR", logger=S3MediaStorageAdapter.__module__),
        pytest.raises(exception) as caught,
    ):
        _ = await storage.download(KEY)
    assert caught.value.__cause__ is cause
    assert isinstance(caught.value, MediaStorageException)
    assert "private value" not in str(vars(caplog.records[0]))
    assert (S3MediaStorageAdapter.__module__, "ERROR") in [
        (record.name, record.levelname) for record in caplog.records
    ]


async def test_endpoint_failure(
    client: AsyncMock, storage: MediaStorage, caplog: pytest.LogCaptureFixture
) -> None:
    client.put_object.side_effect = EndpointConnectionError(
        endpoint_url="https://example.org"
    )

    with pytest.raises(MediaStorageException):
        await storage.upload(KEY, MEDIA)
    assert (S3MediaStorageAdapter.__module__, "ERROR") in [
        (record.name, record.levelname) for record in caplog.records
    ]


@pytest.mark.parametrize("seconds", [0, 604801])
async def test_invalid_url_lifetime(
    client: AsyncMock, storage: MediaStorage, seconds: int
) -> None:
    with pytest.raises(InvalidS3UrlLifetimeException):
        _ = await storage.get_download_url(KEY, expires_in=seconds)
    client.generate_presigned_url.assert_not_awaited()


@pytest.fixture
def client() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def storage(client: AsyncMock) -> MediaStorage:
    return S3MediaStorageAdapter(client, S3Settings(bucket="media"))

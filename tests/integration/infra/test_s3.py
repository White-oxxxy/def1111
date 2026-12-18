import os
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest
from dishka import AsyncContainer
from types_aiobotocore_s3.client import S3Client

from src.application.ports.media_storage.exception import MediaNotFoundException
from src.application.ports.media_storage.port import MediaFile, MediaStorage
from src.infra.adapters.s3.adapter import S3MediaStorageAdapter
from src.infra.adapters.s3.exception import (
    S3ConfigurationException,
)

KEY = "guilds/123/messages/456/image.png"
MEDIA = MediaFile(data=b"private content", content_type="image/png")


async def test_missing_bucket(container: AsyncContainer) -> None:
    with pytest.raises(S3ConfigurationException):
        _ = await container.get(MediaStorage)


async def test_signed_download_url(
    caplog: pytest.LogCaptureFixture, container: AsyncContainer, config_path: Path
) -> None:
    config_path.write_text(
        """[s3]
bucket = "media"
endpoint_url = "https://storage.example.org"
region = "us-east-1"
"""
    )
    settings = {
        "CONFIG_PATH": str(config_path),
        "AWS_ACCESS_KEY_ID": "test",
        "AWS_SECRET_ACCESS_KEY": "test",
    }
    with patch.dict(os.environ, settings, clear=True):
        storage = await container.get(MediaStorage)
        assert storage is await container.get(MediaStorage)
        with caplog.at_level("DEBUG", logger=S3MediaStorageAdapter.__module__):
            url = await storage.get_download_url(KEY, expires_in=300)
    parts = urlsplit(url)
    params = parse_qs(parts.query)
    assert parts.hostname == "storage.example.org"
    assert parts.path == f"/media/{KEY}"
    assert params["X-Amz-Expires"] == ["300"]
    assert "X-Amz-Signature" in params
    assert url not in str(vars(caplog.records[0]))


async def test_media_round_trip(container: AsyncContainer, media_bucket: str) -> None:
    client = await container.get(S3Client)
    storage = await container.get(MediaStorage)
    await client.create_bucket(Bucket=media_bucket)

    try:
        try:
            await storage.upload(KEY, MEDIA)
            assert await storage.download(KEY) == MEDIA
        finally:
            await storage.delete(KEY)

        with pytest.raises(MediaNotFoundException):
            _ = await storage.download(KEY)
    finally:
        await client.delete_bucket(Bucket=media_bucket)

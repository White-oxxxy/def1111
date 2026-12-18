from pathlib import Path
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from httpx2 import AsyncClient, MockTransport, Request, Response

from src.application.ports.media_source.exception import (
    MediaSourceConflictException,
    MediaSourceException,
)
from src.application.ports.media_source.port import MediaSource
from src.infra.adapters.media_files.config_validator import MediaUploadConfigValidator
from src.infra.adapters.media_files.exception import InvalidMediaUploadSettingsException
from src.infra.adapters.media_files.retry import MediaUploadRetryPolicy
from src.infra.adapters.media_files.settings import MediaUploadSettings
from src.infra.adapters.media_source.adapter import CollectorMediaSourceAdapter
from src.infra.adapters.media_source.exception import (
    CollectorMediaConfigurationException,
    CollectorMediaException,
)


@pytest.mark.parametrize(
    ("status", "data", "error"),
    [
        (503, b"private", CollectorMediaException),
        (404, b"private", CollectorMediaException),
        (200, b"short", CollectorMediaException),
        (200, b"oversized", MediaSourceConflictException),
    ],
)
async def test_invalid_source_response(
    status: int,
    data: bytes,
    error: type[MediaSourceException],
    caplog: pytest.LogCaptureFixture,
) -> None:
    def respond(_request: Request) -> Response:
        return Response(status, content=data, headers={"Content-Type": "image/gif"})

    async with AsyncClient(
        base_url="https://collector.example/media/",
        transport=MockTransport(respond),
    ) as client:
        source = CollectorMediaSourceAdapter(client)
        with pytest.raises(error):
            await source.download(uuid4(), size_bytes=7)

    assert "private" not in caplog.text


@pytest.mark.parametrize(
    "endpoint",
    [
        "",
        "/media",
        "https://collector/media?key=1",
        "https://user:password@collector/media",
    ],
)
async def test_invalid_collector_endpoint(
    endpoint: str,
    container: AsyncContainer,
    config_path: Path,
) -> None:
    config_path.write_text(f'[collector]\nurl = "{endpoint}"\n')
    with pytest.raises(CollectorMediaConfigurationException):
        await container.get(MediaSource)


def test_backoff_is_bounded() -> None:
    settings = MediaUploadSettings(
        max_attempts=4, retry_seconds=10, max_retry_seconds=15
    )
    for attempt, maximum in ((1, 10), (2, 15), (3, 15)):
        delay = MediaUploadRetryPolicy.retry_delay(settings, attempt)
        assert delay is not None
        assert maximum / 2 <= delay.total_seconds() <= maximum
    assert MediaUploadRetryPolicy.retry_delay(settings, 4) is None


def test_invalid_media_settings() -> None:
    settings = MediaUploadSettings(lease_seconds=1)
    with pytest.raises(InvalidMediaUploadSettingsException):
        MediaUploadConfigValidator.validate(settings)

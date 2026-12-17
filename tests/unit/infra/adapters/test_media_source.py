from uuid import uuid4

import pytest
from dishka import AsyncContainer
from httpx2 import AsyncClient, MockTransport, Request, Response

from src.application.ports.media_source.exception import (
    MediaSourceConflictException,
    MediaSourceException,
)
from src.application.ports.media_source.port import MediaSource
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
    def respond(request: Request) -> Response:
        return Response(status, content=data, headers={"Content-Type": "image/gif"})

    async with AsyncClient(
        base_url="https://collector.example/media/",
        transport=MockTransport(respond),
    ) as client:
        source = CollectorMediaSourceAdapter(client)
        with pytest.raises(error):
            await source.download(uuid4(), size_bytes=7)

    assert "private" not in caplog.text


@pytest.mark.parametrize("endpoint", ["", "/media", "https://collector/media?key=1"])
async def test_invalid_collector_endpoint(
    endpoint: str,
    container: AsyncContainer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("COLLECTOR_MEDIA_URL", endpoint)
    with pytest.raises(CollectorMediaConfigurationException):
        await container.get(MediaSource)

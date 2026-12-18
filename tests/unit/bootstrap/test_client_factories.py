from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from elasticsearch import AsyncElasticsearch
from httpx2 import AsyncClient
from types_aiobotocore_s3.client import S3Client

from src.application.ports.media_source.port import MediaSource
from src.bootstrap.ioc.container import create_container
from src.infra.adapters.elasticsearch import factory as elasticsearch
from src.infra.adapters.media_source.adapter import CollectorMediaSourceAdapter
from src.infra.adapters.media_source.factory import CollectorMediaClientFactory
from src.infra.adapters.s3 import factory as s3


async def test_collector_client_lifetime(
    config_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path.write_text("""
[collector]
url = "https://collector/media/"
timeout_seconds = 17
follow_redirects = true
""")
    monkeypatch.setenv("CONFIG_PATH", str(config_path))
    monkeypatch.setenv("COLLECTOR_MEDIA_TOKEN", "test-token")
    async with create_container() as app:
        factory = await app.get(CollectorMediaClientFactory)
        async with app() as request:
            source = await request.get(MediaSource)
            assert isinstance(source, CollectorMediaSourceAdapter)
            client = await request.get(AsyncClient)
            assert str(client.base_url) == "https://collector/media/"
            assert client.headers["Authorization"] == "Bearer test-token"
            assert client.timeout.read == 17
            assert client.follow_redirects
            assert not client.trust_env

        async with app() as request:
            assert await request.get(CollectorMediaClientFactory) is factory
            assert await request.get(AsyncClient) is client
            assert await request.get(MediaSource) is source
            assert not client.is_closed

    assert client.is_closed


async def test_elasticsearch_client_closed_on_error(
    config_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path.write_text('[elasticsearch]\nurl = "http://search:9200"')
    monkeypatch.setenv("CONFIG_PATH", str(config_path))
    monkeypatch.setenv("ELASTICSEARCH_API_KEY", "test-key")
    with patch.object(elasticsearch, "AsyncElasticsearch") as constructor:
        close = AsyncMock()
        constructor.return_value.close = close
        with pytest.raises(RuntimeError, match="worker failed"):
            async with create_container() as app:
                await app.get(elasticsearch.ElasticsearchClientFactory)
                constructor.assert_not_called()
                async with app() as request:
                    client = await request.get(AsyncElasticsearch)
                assert await app.get(AsyncElasticsearch) is client
                constructor.assert_called_once_with(
                    "http://search:9200", api_key="test-key"
                )
                close.assert_not_awaited()
                raise RuntimeError("worker failed")
        close.assert_awaited_once()


async def test_s3_client_lifetime(
    config_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path.write_text("""
[s3]
bucket = "media"
endpoint_url = "http://s3:5000"
region = "eu-west-1"
signature_version = "s3v4"
""")
    monkeypatch.setenv("CONFIG_PATH", str(config_path))
    with patch.object(s3, "get_session") as get_session:
        create = get_session.return_value.create_client
        context = create.return_value
        async with create_container() as app:
            await app.get(s3.S3ClientFactory)
            create.assert_not_called()
            async with app() as request:
                client = await request.get(S3Client)
            assert await app.get(S3Client) is client
            create.assert_called_once()
            assert create.call_args.args == ("s3",)
            options = create.call_args.kwargs
            assert options["endpoint_url"] == "http://s3:5000"
            assert options["region_name"] == "eu-west-1"
            assert options["config"].signature_version == "s3v4"
            context.__aenter__.assert_awaited_once()
            context.__aexit__.assert_not_awaited()
        context.__aexit__.assert_awaited_once()

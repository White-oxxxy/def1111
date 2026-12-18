import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from elasticsearch import AsyncElasticsearch
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from src.infra.projections.indices import AnalyticsIndex
from src.infra.projections.message import MessageIndex


@pytest.fixture(scope="session")
def elasticsearch_url() -> Iterator[str]:
    if url := os.getenv("TEST_ELASTICSEARCH_URL"):
        yield url
        return

    server = (
        DockerContainer("elasticsearch:9.2.4")
        .with_env("discovery.type", "single-node")
        .with_env("xpack.security.enabled", "false")
        .with_env("ES_JAVA_OPTS", "-Xms512m -Xmx512m")
        .with_exposed_ports(9200)
        .waiting_for(HttpWaitStrategy(9200, "/_cluster/health?wait_for_status=yellow"))
    )
    with server:
        yield f"http://{server.get_container_host_ip()}:{server.get_exposed_port(9200)}"


@pytest.fixture
def index_prefix() -> str:
    return f"analytics-{uuid4().hex}"


@pytest.fixture
async def message_index(
    config_path: Path,
    index_prefix: str,
    elasticsearch_url: str,
    container: AsyncContainer,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[str]:
    index = f"messages-{uuid4().hex}"
    config_path.write_text(
        f"""[elasticsearch]
url = "{elasticsearch_url}"
message_index = "{index}"
analytics_prefix = "{index_prefix}"
"""
    )
    monkeypatch.delenv("ELASTICSEARCH_API_KEY", raising=False)
    client = await container.get(AsyncElasticsearch)
    try:
        yield index
    finally:
        await client.indices.delete(index=index, ignore_unavailable=True)


@pytest.fixture
async def analytics_prefix(
    message_index: str,
    container: AsyncContainer,
    index_prefix: str,
) -> AsyncIterator[str]:
    client = await container.get(AsyncElasticsearch)
    assert (await container.get(MessageIndex)).name == message_index

    try:
        yield index_prefix
    finally:
        await client.indices.delete(
            index=[index.index_name(index_prefix).name for index in AnalyticsIndex],
            ignore_unavailable=True,
        )

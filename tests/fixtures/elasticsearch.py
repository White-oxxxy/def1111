import os
from collections.abc import AsyncIterator, Iterator
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from elasticsearch import AsyncElasticsearch
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy

from src.infra.projections.indices import AnalyticsIndex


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
async def message_index(
    elasticsearch_url: str,
    container: AsyncContainer,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[str]:
    index = f"messages-{uuid4().hex}"
    monkeypatch.setenv("ELASTICSEARCH_URL", elasticsearch_url)
    monkeypatch.setenv("ELASTICSEARCH_MESSAGE_INDEX", index)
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
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[str]:
    value = f"analytics-{uuid4().hex}"
    monkeypatch.setenv("ELASTICSEARCH_ANALYTICS_PREFIX", value)
    client = await container.get(AsyncElasticsearch)

    try:
        yield value
    finally:
        await client.indices.delete(
            index=[index.index_name(value).name for index in AnalyticsIndex],
            ignore_unavailable=True,
        )

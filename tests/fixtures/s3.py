import os
from collections.abc import Iterator
from uuid import uuid4

import pytest
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy


@pytest.fixture(scope="session")
def s3_endpoint() -> Iterator[str]:
    if endpoint := os.getenv("TEST_S3_ENDPOINT_URL"):
        yield endpoint
        return

    server = (
        DockerContainer("motoserver/moto:5.1.14")
        .with_exposed_ports(5000)
        .waiting_for(HttpWaitStrategy(5000, "/"))
    )
    with server:
        yield f"http://{server.get_container_host_ip()}:{server.get_exposed_port(5000)}"


@pytest.fixture
def media_bucket(monkeypatch: pytest.MonkeyPatch, s3_endpoint: str) -> str:
    bucket = f"media-{uuid4().hex}"
    monkeypatch.setenv("S3_BUCKET", bucket)
    monkeypatch.setenv("S3_ENDPOINT_URL", s3_endpoint)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    return bucket

import os
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from testcontainers.community.kafka import KafkaContainer
from testcontainers.core.container import DockerContainer
from testcontainers.core.network import Network
from testcontainers.core.wait_strategies import HttpWaitStrategy


@dataclass(frozen=True, slots=True)
class KafkaEndpoints:
    bootstrap: str
    registry: str


@pytest.fixture(scope="session")
def kafka() -> Iterator[KafkaEndpoints]:
    if (
        "TEST_KAFKA_BOOTSTRAP_SERVERS" in os.environ
        and "TEST_SCHEMA_REGISTRY_URL" in os.environ
    ):
        yield KafkaEndpoints(
            os.environ["TEST_KAFKA_BOOTSTRAP_SERVERS"],
            os.environ["TEST_SCHEMA_REGISTRY_URL"],
        )
        return

    with Network() as network:
        broker = (
            KafkaContainer("confluentinc/cp-kafka:7.8.0")
            .with_kraft()
            .with_network(network)
            .with_network_aliases("kafka")
        )
        registry = (
            DockerContainer("confluentinc/cp-schema-registry:7.8.0")
            .with_network(network)
            .with_env("SCHEMA_REGISTRY_HOST_NAME", "schema-registry")
            .with_env(
                "SCHEMA_REGISTRY_KAFKASTORE_BOOTSTRAP_SERVERS", "PLAINTEXT://kafka:9092"
            )
            .with_env("SCHEMA_REGISTRY_KAFKASTORE_TOPIC_REPLICATION_FACTOR", "1")
            .with_exposed_ports(8081)
            .waiting_for(HttpWaitStrategy(8081, "/subjects"))
        )

        with broker, registry:
            yield KafkaEndpoints(
                broker.get_bootstrap_server(),
                f"http://{registry.get_container_host_ip()}:{registry.get_exposed_port(8081)}",
            )

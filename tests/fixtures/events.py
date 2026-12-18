from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from dishka import AsyncContainer, make_async_container

from src.bootstrap.ioc.container import create_container
from src.bootstrap.ioc.providers.infra.convertors import ConvertorsProvider
from src.infra.adapters.inbox_outbox.convertors.contracts import IntegrationEventTypeMap
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.inbox import (
    IntegrationEventInboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.domain import (
    DomainEventOutboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.integration import (
    OutboxMessageIntegrationEventConvertor,
)
from tests.ioc.database import SessionContextProvider
from tests.ioc.integration_events import EmptyEventTypeMapProvider


@pytest.fixture
async def container(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncContainer]:
    monkeypatch.setenv("CONFIG_PATH", str(config_path))
    app = create_container(SessionContextProvider())
    try:
        yield app
    finally:
        await app.close()


@pytest.fixture
async def empty_container() -> AsyncIterator[AsyncContainer]:
    app = make_async_container(ConvertorsProvider(), EmptyEventTypeMapProvider())
    try:
        yield app
    finally:
        await app.close()


@pytest.fixture
async def contracts(container: AsyncContainer) -> IntegrationEventTypeMap:
    return await container.get(IntegrationEventTypeMap)


@pytest.fixture
async def domain(container: AsyncContainer) -> DomainEventIntegrationEventConvertor:
    return await container.get(DomainEventIntegrationEventConvertor)


@pytest.fixture
async def incoming(container: AsyncContainer) -> IntegrationEventInboxMessageConvertor:
    return await container.get(IntegrationEventInboxMessageConvertor)


@pytest.fixture
async def writer(container: AsyncContainer) -> DomainEventOutboxMessageConvertor:
    return await container.get(DomainEventOutboxMessageConvertor)


@pytest.fixture
async def reader(container: AsyncContainer) -> OutboxMessageIntegrationEventConvertor:
    return await container.get(OutboxMessageIntegrationEventConvertor)

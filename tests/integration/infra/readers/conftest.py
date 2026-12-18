from collections.abc import AsyncIterator, Awaitable, Callable

import pytest
from dishka import AsyncContainer
from elasticsearch import AsyncElasticsearch

from src.application.projection.base import ProjectionHandler
from src.domain.event_store.base import AggregateType
from src.infra.projections.indices import AnalyticsIndex, AnalyticsIndices


@pytest.fixture
async def readers(
    analytics_prefix: str,
    container: AsyncContainer,
) -> AsyncIterator[AsyncContainer]:
    assert (await container.get(AnalyticsIndices)).prefix == analytics_prefix
    async with container() as request:
        await request.get(dict[AggregateType, ProjectionHandler])
        yield request


@pytest.fixture
async def refresh(
    container: AsyncContainer,
    analytics_prefix: str,
    message_index: str,
) -> Callable[[], Awaitable[None]]:
    client = await container.get(AsyncElasticsearch)

    async def refresh_indices() -> None:
        await client.indices.refresh(
            index=[
                message_index,
                *(index.index_name(analytics_prefix).name for index in AnalyticsIndex),
            ]
        )

    return refresh_indices

from collections.abc import AsyncIterator, Awaitable, Callable

import pytest
from dishka import AsyncContainer
from elasticsearch import AsyncElasticsearch

from src.infra.projections.analytics import AnalyticsProjectionWriter
from src.infra.projections.indices import AnalyticsIndex


@pytest.fixture
async def readers(
    analytics_prefix: str,
    container: AsyncContainer,
) -> AsyncIterator[AsyncContainer]:
    await container.get(AnalyticsProjectionWriter)

    async with container() as request:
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

from collections.abc import AsyncIterator

import pytest
from dishka import AsyncContainer
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.fixture
async def scope(
    container: AsyncContainer,
    session: AsyncSession,
) -> AsyncIterator[AsyncContainer]:
    async with container(context={AsyncSession: session}) as request:
        yield request

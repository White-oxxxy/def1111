from dataclasses import replace

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageAlreadyExistException,
    InboxMessageNotFoundException,
)
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.db.models.inbox import InboxMessageModel
from tests.fixtures.processors import Processors


async def test_subscriptions_deduplicate_and_finish_independently(
    processors: Processors,
) -> None:
    event = processors.domain.to_integration_event(processors.event)
    inbox = processors.inbox
    command = InboxSubscription.COMMAND
    projection = InboxSubscription.PROJECTION

    async with processors.manager.transaction():
        await inbox.add(event, subscription=command)
        await inbox.add(event, subscription=projection)

        assert await inbox.to_processed(subscription=command) == [event]
        assert await inbox.get_next_pending(subscription=command) is None
        with pytest.raises(InboxMessageNotFoundException):
            await inbox.mark_as_failed(event.event_id, subscription=projection)
        assert await inbox.get_next_pending(subscription=projection) == event
        await inbox.mark_as_processed(event.event_id, subscription=projection)
        await inbox.mark_as_failed(event.event_id, subscription=command)

    with pytest.raises(InboxMessageAlreadyExistException):
        async with processors.manager.transaction():
            await inbox.add(event, subscription=projection)

    result = await processors.session.execute(
        select(InboxMessageModel.subscription, InboxMessageModel.status)
    )
    assert set(result) == {
        (command, MessageStatus.FAILED),
        (projection, MessageStatus.PROCESSED),
    }


async def test_locked_command_does_not_block_projection(processors: Processors) -> None:
    event = processors.domain.to_integration_event(processors.event)
    command = InboxSubscription.COMMAND
    projection = InboxSubscription.PROJECTION
    async with processors.manager.transaction():
        await processors.inbox.add(event, subscription=command)
        await processors.inbox.add(event, subscription=projection)

    async with processors.manager.transaction():
        assert await processors.inbox.get_next_pending(subscription=command) == event

        async with AsyncSession(processors.session.bind) as session, session.begin():
            worker = replace(processors.inbox, _session=session)
            assert await worker.get_next_pending(subscription=projection) == event
            await worker.mark_as_processed(event.event_id, subscription=projection)

        await processors.inbox.mark_as_processed(event.event_id, subscription=command)

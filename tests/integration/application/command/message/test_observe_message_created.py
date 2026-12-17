from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.command.message.observe_message_created.command import (
    ObserveMessageCreatedCommand,
)
from src.application.command.message.observe_message_created.handler import (
    ObserveMessageCreatedCommandHandler,
)
from src.domain.event.message import MessageCreatedDomainEvent
from src.domain.values.message.base import MessageContentValue, MessageTextValue
from src.infra.adapters.inbox_outbox.message import MessageStatus
from src.infra.db.models.event_store import AggregateStreamModel, DomainEventModel
from src.infra.db.models.outbox import OutboxMessageModel


@pytest.fixture
def command() -> ObserveMessageCreatedCommand:
    now = datetime.now(UTC)

    return ObserveMessageCreatedCommand(
        observation_id=uuid4(),
        guild_id="11",
        channel_id="22",
        message_id="44",
        observed_at=now,
        sent_at=now,
        author_id="55",
        content=MessageContentValue(text=MessageTextValue("Привет"), media=()),
    )


async def test_created_message_and_outbox_share_transaction(
    container: AsyncContainer,
    session: AsyncSession,
    command: ObserveMessageCreatedCommand,
) -> None:
    async with container(context={AsyncSession: session}) as request:
        handler = await request.get(ObserveMessageCreatedCommandHandler)

        async with session.begin():
            await handler.handle(command)

        async with session.begin():
            await handler.handle(replace(command, observation_id=uuid4()))

    stream = (await session.scalars(select(AggregateStreamModel))).one()
    event = (await session.scalars(select(DomainEventModel))).one()
    outbox = (await session.scalars(select(OutboxMessageModel))).one()

    assert (
        stream.current_version
        == event.aggregate_version
        == outbox.aggregate_version
        == 1
    )
    assert stream.aggregate_id == event.aggregate_id
    assert outbox.aggregate_id == str(event.aggregate_id)
    assert event.observation_id == command.observation_id
    assert event.event_id == outbox.event_id != command.observation_id
    assert event.event_type == outbox.event_type == MessageCreatedDomainEvent.event_name
    assert outbox.status == MessageStatus.PENDING


async def test_caller_can_roll_back_message_and_outbox(
    container: AsyncContainer,
    session: AsyncSession,
    command: ObserveMessageCreatedCommand,
) -> None:
    async with container(context={AsyncSession: session}) as request:
        handler = await request.get(ObserveMessageCreatedCommandHandler)
        await handler.handle(command)
        assert await session.scalar(select(OutboxMessageModel.event_id)) is not None
        await session.rollback()

    assert await session.scalar(select(AggregateStreamModel.aggregate_id)) is None
    assert await session.scalar(select(DomainEventModel.event_id)) is None
    assert await session.scalar(select(OutboxMessageModel.event_id)) is None

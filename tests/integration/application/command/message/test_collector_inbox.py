from datetime import UTC, datetime
from typing import Literal
from unittest.mock import DEFAULT, AsyncMock
from uuid import uuid4

import pytest
from dishka import AsyncContainer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.event_bus import EventBus
from src.application.ports.transactional_manager import TransactionalManager
from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDiscoveredInHistoryDomainEvent,
)
from src.infra.adapters.inbox_outbox.message import InboxSubscription, MessageStatus
from src.infra.adapters.inbox_outbox.ports.inbox import Inbox
from src.infra.adapters.inbox_outbox.processors.inbox import InboxProcessor
from src.infra.adapters.message_broker.integration_events.observation import (
    MessageDeletionObservedIntegrationEvent,
    MessageObservedIntegrationEvent,
    MessagesBulkDeletionObservedIntegrationEvent,
    MessageUpdateObservedIntegrationEvent,
    ObservedContent,
)
from src.infra.adapters.observations.message import MessageObservedHandler
from src.infra.db.models.event_store import DomainEventModel
from src.infra.db.models.inbox import InboxMessageModel
from src.infra.db.models.outbox import OutboxMessageModel


@pytest.mark.parametrize(
    ("source", "expected_type"),
    [
        ("gateway", MessageCreatedDomainEvent.event_name),
        ("history", MessageDiscoveredInHistoryDomainEvent.event_name),
    ],
)
async def test_external_observation_becomes_local_event(
    database_request: AsyncContainer,
    session: AsyncSession,
    source: Literal["gateway", "history"],
    expected_type: str,
) -> None:
    manager = await database_request.get(TransactionalManager)
    inbox = await database_request.get(Inbox)
    now = datetime.now(UTC)
    observation_id = uuid4()
    incoming = MessageObservedIntegrationEvent(
        aggregate_id=str(observation_id),
        observation_id=observation_id,
        source=source,
        guild_id="11",
        channel_id="22",
        message_id="44",
        message_type=7,
        author_id="55",
        author_is_bot=False,
        observed_at=now,
        sent_at=now,
    )

    async with manager.transaction():
        await inbox.add(incoming, subscription=InboxSubscription.COMMAND)

    handler = await database_request.get(MessageObservedHandler)
    processor = InboxProcessor(
        inbox,
        manager,
        handler.handle,
        subscription=InboxSubscription.COMMAND,
    )
    assert await processor.process_next() == MessageStatus.PROCESSED
    assert await processor.process_next() is None

    stored = (await session.scalars(select(InboxMessageModel))).one()
    event = (await session.scalars(select(DomainEventModel))).one()
    outbox = (await session.scalars(select(OutboxMessageModel))).one()

    assert stored.event_id == incoming.event_id
    assert stored.status == MessageStatus.PROCESSED
    assert event.observation_id == incoming.observation_id
    assert str(event.aggregate_id) != incoming.aggregate_id
    assert event.event_id not in {incoming.event_id, incoming.observation_id}
    assert outbox.event_id == event.event_id
    assert outbox.event_type == expected_type
    assert event.payload["message_type"] == outbox.payload["message_type"] == 7
    assert event.payload["author_is_bot"] is False
    assert outbox.source_context == "Analytics"


async def test_bulk_delete_outbox_failure_leaves_inbox_pending(
    database_request: AsyncContainer,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = await database_request.get(TransactionalManager)
    inbox = await database_request.get(Inbox)
    observation_id = uuid4()
    incoming = MessagesBulkDeletionObservedIntegrationEvent(
        aggregate_id=str(observation_id),
        observation_id=observation_id,
        source="gateway",
        message_ids=("3", "4"),
        guild_id="1",
        channel_id="2",
        observed_at=datetime.now(UTC),
    )
    async with manager.transaction():
        await inbox.add(incoming, subscription=InboxSubscription.COMMAND)

    handler = await database_request.get(MessageObservedHandler)
    bus = await database_request.get(EventBus)

    processor = InboxProcessor(
        inbox,
        manager,
        handler.handle,
        subscription=InboxSubscription.COMMAND,
    )
    with monkeypatch.context() as patch:
        publish = AsyncMock(
            wraps=bus.publish, side_effect=[DEFAULT, RuntimeError("Outbox unavailable")]
        )
        patch.setattr(bus, "publish", publish)
        with pytest.raises(RuntimeError, match="Outbox unavailable"):
            await processor.process_next()

    async with session.begin():
        assert (
            await session.scalar(select(InboxMessageModel.status))
            == MessageStatus.PENDING
        )
        assert await session.scalar(select(DomainEventModel.event_id)) is None
        assert await session.scalar(select(OutboxMessageModel.event_id)) is None

    assert await processor.process_next() == MessageStatus.PROCESSED
    assert len((await session.scalars(select(OutboxMessageModel))).all()) == 4


async def test_edit_then_delete_unknown_message(
    database_request: AsyncContainer,
    session: AsyncSession,
) -> None:
    manager = await database_request.get(TransactionalManager)
    inbox = await database_request.get(Inbox)
    handler = await database_request.get(MessageObservedHandler)
    processor = InboxProcessor(
        inbox,
        manager,
        handler.handle,
        subscription=InboxSubscription.COMMAND,
    )
    now = datetime.now(UTC)
    edit_id, deletion_id = uuid4(), uuid4()
    edit = MessageUpdateObservedIntegrationEvent(
        aggregate_id=str(edit_id),
        observation_id=edit_id,
        source="gateway",
        guild_id="11",
        channel_id="22",
        message_id="44",
        observed_at=now,
        edited_at=now,
        content=ObservedContent(text=""),
    )
    deletion = MessageDeletionObservedIntegrationEvent(
        aggregate_id=str(deletion_id),
        observation_id=deletion_id,
        source="gateway",
        guild_id="11",
        channel_id="22",
        message_id="44",
        observed_at=now,
    )
    for incoming in (edit, deletion):
        async with manager.transaction():
            await inbox.add(incoming, subscription=InboxSubscription.COMMAND)

        assert await processor.process_next() == MessageStatus.PROCESSED

    events = (await session.scalars(select(DomainEventModel))).all()
    assert {event.observation_id for event in events} == {edit_id, deletion_id}
    outgoing = (await session.scalars(select(OutboxMessageModel))).all()
    assert {event.event_type for event in outgoing} == {
        "analytics.message.edited",
        "analytics.message.deleted",
        "analytics.reaction.message_closed",
    }
    assert all(event.source_context == "Analytics" for event in outgoing)

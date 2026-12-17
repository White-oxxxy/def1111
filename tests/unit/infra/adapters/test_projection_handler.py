from dataclasses import replace
from unittest.mock import AsyncMock

import pytest

from src.application.ports.projection_offsets import ProjectionOffsets
from src.application.projection.base import ProjectionHandler
from src.application.projection.coordinator import ProjectionCoordinator
from src.domain.event.message import MessageCreatedDomainEvent
from src.domain.event_store.base import AggregateType, EventStore
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.core import (
    EventDeletedIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.message import (
    MessageCreatedIntegrationEvent,
)
from src.infra.projections.handler import AnalyticsProjectionHandler
from tests.factories.events import make_event


async def test_wrong_guild_or_unrelated_notification_is_rejected(
    domain: DomainEventIntegrationEventConvertor,
    event: EventDeletedIntegrationEvent,
) -> None:
    created = make_event(MessageCreatedDomainEvent)
    incoming = domain.to_integration_event(created)
    assert isinstance(incoming, MessageCreatedIntegrationEvent)
    store = AsyncMock(spec=EventStore)
    store.find_stream.return_value = None
    store.get_current_agg_version.return_value = created.aggregate_version
    offsets = AsyncMock(spec=ProjectionOffsets)
    messages = AsyncMock(spec=ProjectionHandler)
    handler = AnalyticsProjectionHandler(
        ProjectionCoordinator(
            _event_store=store,
            _offsets=offsets,
            _handlers={AggregateType.MESSAGE: messages},
        )
    )
    for invalid in (
        event,
        replace(incoming, aggregate_id="invalid"),
        replace(incoming, aggregate_version=None),
        replace(incoming, guild_discord_id="wrong"),
    ):
        with pytest.raises(InboxMessageRejectedException) as caught:
            await handler(invalid)
        assert caught.value.event_id == invalid.event_id

    store.find_stream.assert_awaited_once()
    assert store.find_stream.await_args.args[0].guild_id == "wrong"
    offsets.get_for_update.assert_not_awaited()
    messages.handle.assert_not_awaited()

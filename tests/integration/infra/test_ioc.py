from dataclasses import dataclass, replace
from typing import Literal

import pytest
from dishka import AsyncContainer

from src.domain.event.message import MessageCreatedDomainEvent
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
from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventConversionException,
    IntegrationEventNotRegisteredException,
)
from src.infra.adapters.inbox_outbox.message import InboxSubscription
from src.infra.adapters.message_broker.integration_events.message import (
    MessageCreatedIntegrationEvent,
    MessageIntegrationEvent,
)
from tests.factories.events import make_event


async def test_contract_versions_and_container_isolation(
    domain: DomainEventIntegrationEventConvertor, empty_container: AsyncContainer
) -> None:
    @dataclass(frozen=True, slots=True, kw_only=True)
    class AdditionalEvent(MessageIntegrationEvent):
        event_type: Literal["test.additional"] = "test.additional"

    @dataclass(frozen=True, slots=True, kw_only=True)
    class AdditionalEventV2(AdditionalEvent):
        event_version: int = 2

    contracts = await empty_container.get(IntegrationEventTypeMap)
    writer = await empty_container.get(DomainEventOutboxMessageConvertor)
    reader = await empty_container.get(OutboxMessageIntegrationEventConvertor)
    incoming = await empty_container.get(IntegrationEventInboxMessageConvertor)
    event = make_event(MessageCreatedDomainEvent)

    with pytest.raises(IntegrationEventNotRegisteredException):
        _ = writer.to_message(event)
    contracts.register(MessageCreatedDomainEvent, AdditionalEvent)
    previous = writer.to_message(event)
    contracts.register(MessageCreatedDomainEvent, AdditionalEventV2)
    contracts.register(MessageCreatedDomainEvent, AdditionalEvent)
    current = writer.to_message(event)
    published = reader.to_event(current)
    inbox = incoming.to_message(published, subscription=InboxSubscription.PROJECTION)
    assert type(reader.to_event(previous)) is AdditionalEvent
    assert type(published) is AdditionalEventV2
    assert current.event_version == 2
    assert inbox.event_version == 2
    assert incoming.to_event(inbox) == published
    assert type(domain.to_integration_event(event)) is MessageCreatedIntegrationEvent

    with pytest.raises(IntegrationEventNotRegisteredException):
        _ = reader.to_event(replace(current, event_version=3))

    with pytest.raises(IntegrationEventConversionException):
        _ = reader.to_event(replace(current, payload={"event_version": 1}))

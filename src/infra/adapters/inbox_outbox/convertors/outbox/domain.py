from dataclasses import dataclass

from src.domain.event.base import DomainEvent
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.integration import (
    OutboxMessageIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.message import OutboxMessage


@dataclass(
    frozen=True,
    slots=True,
)
class DomainEventOutboxMessageConvertor:
    _domain_convertor: DomainEventIntegrationEventConvertor
    _message_convertor: OutboxMessageIntegrationEventConvertor

    def to_message(self, event: DomainEvent) -> OutboxMessage:
        integration_event = self._domain_convertor.to_integration_event(event)

        return self._message_convertor.to_message(integration_event)

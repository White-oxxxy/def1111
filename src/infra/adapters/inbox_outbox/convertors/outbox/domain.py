from src.domain.event.base import DomainEvent
from src.infra.adapters.inbox_outbox.message import OutboxMessage


class DomainEventOutboxMessageConvertor:
    def to_message(self, event: DomainEvent) -> OutboxMessage: ...
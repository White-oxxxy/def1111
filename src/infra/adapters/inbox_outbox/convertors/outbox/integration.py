from src.infra.adapters.inbox_outbox.message import OutboxMessage
from src.infra.adapters.message_broker.integration_event import BaseIntegrationEvent


class OutboxMessageIntegrationEventConvertor:
    def to_event(self, message: OutboxMessage) -> BaseIntegrationEvent: ...
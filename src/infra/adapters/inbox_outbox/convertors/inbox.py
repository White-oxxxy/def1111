from src.infra.adapters.inbox_outbox.message import InboxMessage
from src.infra.adapters.message_broker.integration_event import BaseIntegrationEvent


class IntegrationEventInboxMessageConvertor:
    def to_message(self, event: BaseIntegrationEvent) -> InboxMessage: ...

    def to_event(self, message: InboxMessage) -> BaseIntegrationEvent: ...
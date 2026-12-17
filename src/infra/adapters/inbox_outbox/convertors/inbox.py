from adaptix import P
from adaptix.conversion import (
    allow_unlinked_optional,
    impl_converter,
    link,
    link_function,
)

from src.infra.adapters.inbox_outbox.convertors.integration import (
    IntegrationEventMessageConvertor,
)
from src.infra.adapters.inbox_outbox.message import InboxMessage, InboxSubscription
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)


class IntegrationEventInboxMessageConvertor:
    def __init__(self, convertor: IntegrationEventMessageConvertor) -> None:
        self._convertor = convertor

    @staticmethod
    @impl_converter(
        recipe=[
            link(P[BaseIntegrationEvent].accurate_at, P[InboxMessage].created_at),
            link_function(
                IntegrationEventMessageConvertor.payload,
                P[InboxMessage].payload,
            ),
            allow_unlinked_optional(
                P[InboxMessage].id
                | P[InboxMessage].status
                | P[InboxMessage].processed_at
            ),
        ]
    )
    def _convert_to_message(
        event: BaseIntegrationEvent,
        subscription: InboxSubscription,
    ) -> InboxMessage: ...

    def to_message(
        self,
        event: BaseIntegrationEvent,
        *,
        subscription: InboxSubscription,
    ) -> InboxMessage:
        self._convertor.validate(event)

        return self._convert_to_message(event, subscription)

    def to_event(self, message: InboxMessage) -> BaseIntegrationEvent:
        return self._convertor.to_event(message=message)

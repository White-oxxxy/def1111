from adaptix import P
from adaptix.conversion import (
    allow_unlinked_optional,
    get_converter,
    link,
    link_function,
)

from src.infra.adapters.inbox_outbox.convertors.integration import (
    IntegrationEventMessageConvertor,
)
from src.infra.adapters.inbox_outbox.message import InboxMessage
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)


class IntegrationEventInboxMessageConvertor:
    _convert_to_message: staticmethod[[BaseIntegrationEvent], InboxMessage] = (
        staticmethod(
            get_converter(
                src=BaseIntegrationEvent,
                dst=InboxMessage,
                recipe=[
                    link(
                        P[BaseIntegrationEvent].accurate_at, P[InboxMessage].created_at
                    ),
                    link_function(
                        IntegrationEventMessageConvertor.payload,
                        P[InboxMessage].payload,
                    ),
                    allow_unlinked_optional(
                        P[InboxMessage].id
                        | P[InboxMessage].status
                        | P[InboxMessage].processed_at
                    ),
                ],
            )
        )
    )

    def __init__(self, convertor: IntegrationEventMessageConvertor) -> None:
        self._convertor = convertor

    def to_message(self, event: BaseIntegrationEvent) -> InboxMessage:
        self._convertor.validate(event)

        message: InboxMessage = (
            IntegrationEventInboxMessageConvertor._convert_to_message(event)
        )

        return message

    def to_event(self, message: InboxMessage) -> BaseIntegrationEvent:
        event = self._convertor.to_event(message=message)

        return event

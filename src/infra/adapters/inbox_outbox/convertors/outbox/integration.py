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
from src.infra.adapters.inbox_outbox.message import OutboxMessage
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)


class OutboxMessageIntegrationEventConvertor:
    _convert_to_message: staticmethod[[BaseIntegrationEvent], OutboxMessage] = (
        staticmethod(
            get_converter(
                src=BaseIntegrationEvent,
                dst=OutboxMessage,
                recipe=[
                    link(
                        P[BaseIntegrationEvent].accurate_at, P[OutboxMessage].created_at
                    ),
                    link_function(
                        IntegrationEventMessageConvertor.payload,
                        P[OutboxMessage].payload,
                    ),
                    allow_unlinked_optional(
                        P[OutboxMessage].id
                        | P[OutboxMessage].status
                        | P[OutboxMessage].published_at
                    ),
                ],
            )
        )
    )

    def __init__(self, convertor: IntegrationEventMessageConvertor) -> None:
        self._convertor = convertor

    def to_message(self, event: BaseIntegrationEvent) -> OutboxMessage:
        self._convertor.validate(event, outgoing=True)

        message: OutboxMessage = (
            OutboxMessageIntegrationEventConvertor._convert_to_message(event)
        )

        return message

    def to_event(self, message: OutboxMessage) -> BaseIntegrationEvent:
        event = self._convertor.to_event(message=message)

        return event

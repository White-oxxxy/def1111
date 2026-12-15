from adaptix import P
from adaptix.conversion import (
    allow_unlinked_optional,
    get_converter,
    link,
    link_constant,
)

from src.infra.adapters.inbox_outbox.message import OutboxMessage
from src.infra.db.models.outbox import OutboxMessageModel

convert_outbox_message_to_model = get_converter(
    src=OutboxMessage,
    dst=OutboxMessageModel,
    recipe=[
        link(P[OutboxMessage].created_at, P[OutboxMessageModel].event_created_at),
        link_constant(P[OutboxMessageModel].created_at, value=None),
        allow_unlinked_optional(P[OutboxMessageModel].updated_at),
    ],
)

convert_outbox_model_to_message = get_converter(
    src=OutboxMessageModel,
    dst=OutboxMessage,
    recipe=[link(P[OutboxMessageModel].event_created_at, P[OutboxMessage].created_at)],
)


class OutboxMessageModelConvertor:
    @staticmethod
    def to_orm(message: OutboxMessage) -> OutboxMessageModel:
        model: OutboxMessageModel = convert_outbox_message_to_model(message)

        return model

    @staticmethod
    def from_orm(model: OutboxMessageModel) -> OutboxMessage:
        message: OutboxMessage = convert_outbox_model_to_message(model)

        return message

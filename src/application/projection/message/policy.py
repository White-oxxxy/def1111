from dataclasses import replace

from src.application.ports.readers.message_feed.read_model import MessageReadModel
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.values.message.base import MessageContentValue


class MessageVisibilityPolicy:
    @staticmethod
    def content(aggregate: MessageAggregate) -> MessageContentValue | None:
        return None if aggregate.deleted_at is not None else aggregate.content

    @staticmethod
    def redact(message: MessageReadModel) -> MessageReadModel:
        if message.deleted:
            return replace(message, text=None, media=None)

        return message

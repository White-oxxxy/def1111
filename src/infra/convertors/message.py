from datetime import UTC, datetime

from adaptix import Chain, Retort, dumper, loader
from adaptix.load_error import LoadError

from src.application.ports.readers.message_feed.exception import (
    InvalidMessageProjectionException,
)
from src.application.ports.readers.message_feed.read_model import MessageReadModel
from src.application.projection.message.policy import MessageVisibilityPolicy


class MessageDocumentConvertor:
    _retort = Retort(
        recipe=[
            dumper(MessageReadModel, MessageVisibilityPolicy.redact, chain=Chain.FIRST),
            loader(MessageReadModel, MessageVisibilityPolicy.redact, chain=Chain.LAST),
            dumper(datetime, lambda value: value.astimezone(UTC).isoformat()),
        ]
    )

    def to_document(self, message: MessageReadModel) -> dict[str, object]:
        return self._retort.dump(message)

    def from_document(self, document: dict[str, object]) -> MessageReadModel:
        try:
            return self._retort.load(document, MessageReadModel)

        except LoadError as err:
            raise InvalidMessageProjectionException() from err

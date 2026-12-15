from dataclasses import replace
from datetime import UTC, datetime
from typing import cast

from adaptix import Retort, dumper
from adaptix.load_error import LoadError

from src.application.ports.message_feed.exception import (
    InvalidMessageProjectionException,
)
from src.application.ports.message_feed.read_model import MessageReadModel
from src.infra.adapters.elasticsearch.exception import ElasticsearchDocumentException


class MessageDocumentConvertor:
    _retort = Retort(
        recipe=[dumper(datetime, lambda value: value.astimezone(UTC).isoformat())]
    )

    @staticmethod
    def _redact(message: MessageReadModel) -> MessageReadModel:
        if message.deleted:
            return replace(message, text=None, media=None)

        return message

    def to_document(self, message: MessageReadModel) -> dict[str, object]:
        return cast(dict[str, object], self._retort.dump(self._redact(message)))

    def from_document(self, document: dict[str, object]) -> MessageReadModel:
        try:
            return self._redact(self._retort.load(document, MessageReadModel))
        except (LoadError, InvalidMessageProjectionException) as err:
            raise ElasticsearchDocumentException() from err

from dataclasses import replace
from datetime import UTC, datetime
from operator import attrgetter
from typing import cast

from adaptix import P, Retort, dumper
from adaptix.conversion import coercer, get_converter
from adaptix.load_error import LoadError

from src.application.ports.readers.message_feed.exception import (
    InvalidMessageProjectionException,
)
from src.application.ports.readers.message_feed.read_model import (
    MessageMedia,
    MessageReadModel,
)
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.values.message.media import (
    MediaContentTypeValue,
    MediaDiscordIdValue,
    MediaFilenameDiscordValue,
    MessageMediaKind,
    MessageMediaSource,
    MessageMediaValue,
)


class MessageReadModelConvertor:
    _media: staticmethod[[MessageMediaValue], MessageMedia] = staticmethod(
        get_converter(
            src=MessageMediaValue,
            dst=MessageMedia,
            recipe=[
                coercer(MediaDiscordIdValue, str, attrgetter("value")),
                coercer(MessageMediaKind, P.ANY, attrgetter("value")),
                coercer(MessageMediaSource, P.ANY, attrgetter("value")),
                coercer(MediaFilenameDiscordValue, str, attrgetter("value")),
                coercer(MediaContentTypeValue, str, attrgetter("value")),
            ],
        )
    )

    @classmethod
    def from_aggregate(
        cls,
        aggregate: MessageAggregate,
        *,
        edited_at: datetime | None,
    ) -> MessageReadModel:
        if (
            not aggregate.guild_discord_id
            or not aggregate.message_discord_id
            or not aggregate.channel_discord_id
        ):
            raise InvalidMessageProjectionException()

        deleted = aggregate.deleted_at is not None
        content = None if deleted else aggregate.content
        media = None

        if content is not None and content.media is not None:
            media = tuple(map(cls._media, content.media))

        return MessageReadModel(
            guild_discord_id=aggregate.guild_discord_id.value,
            message_discord_id=aggregate.message_discord_id.value,
            aggregate_version=aggregate.current_version.value,
            channel_discord_id=aggregate.channel_discord_id.value,
            author_discord_id=aggregate.author_discord_id.value
            if aggregate.author_discord_id
            else None,
            webhook_discord_id=aggregate.webhook_discord_id.value
            if aggregate.webhook_discord_id
            else None,
            sent_at=aggregate.sent_at,
            edited_at=edited_at,
            deleted=deleted,
            text=content.text.value if content and content.text else None,
            media=media,
        )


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

        except LoadError as err:
            raise InvalidMessageProjectionException() from err

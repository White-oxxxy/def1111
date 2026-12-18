from datetime import datetime
from operator import attrgetter

from adaptix import P
from adaptix.conversion import coercer, from_param, get_converter, impl_converter, link

from src.application.ports.readers.message_feed.read_model import (
    MessageMedia,
    MessageReadModel,
)
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.message import MessageDomainEvent
from src.domain.values.message.base import MessageContentValue
from src.domain.values.message.media import (
    MediaContentTypeValue,
    MediaDiscordIdValue,
    MediaFilenameDiscordValue,
    MessageMediaKind,
    MessageMediaSource,
    MessageMediaValue,
)


def _text(content: MessageContentValue | None) -> str | None:
    return content.text.value if content and content.text else None


def _media(content: MessageContentValue | None) -> tuple[MessageMedia, ...] | None:
    if content is None or content.media is None:
        return None

    return tuple(map(MessageReadModelConvertor.to_media, content.media))


def _author(message: MessageAggregate) -> str | None:
    return message.author_discord_id.value if message.author_discord_id else None


def _webhook(message: MessageAggregate) -> str | None:
    return message.webhook_discord_id.value if message.webhook_discord_id else None


class MessageReadModelConvertor:
    to_media: staticmethod[[MessageMediaValue], MessageMedia] = staticmethod(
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

    @staticmethod
    @impl_converter(
        recipe=[
            link(P.guild_discord_id, P.guild_discord_id, coercer=attrgetter("value")),
            link(
                P.message_discord_id, P.message_discord_id, coercer=attrgetter("value")
            ),
            link(
                P.channel_discord_id, P.channel_discord_id, coercer=attrgetter("value")
            ),
            link(
                from_param("message"),
                P.aggregate_version,
                coercer=attrgetter("current_version.value"),
            ),
            link(from_param("message"), P.author_discord_id, coercer=_author),
            link(from_param("message"), P.webhook_discord_id, coercer=_webhook),
            link(
                from_param("message"),
                P.message_type,
                coercer=attrgetter("message_type"),
            ),
            link(
                from_param("message"),
                P.author_is_bot,
                coercer=attrgetter("author_is_bot"),
            ),
            link(from_param("message"), P.sent_at, coercer=attrgetter("sent_at")),
            link(
                from_param("message"),
                P.deleted,
                coercer=lambda message: message.deleted_at is not None,
            ),
            link(from_param("content"), P.text, coercer=_text),
            link(from_param("content"), P.media, coercer=_media),
        ]
    )
    def from_aggregate(
        event: MessageDomainEvent,
        message: MessageAggregate,
        *,
        edited_at: datetime | None,
        content: MessageContentValue | None,
    ) -> MessageReadModel: ...

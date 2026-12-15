from collections.abc import Callable
from functools import cache
from operator import attrgetter

from adaptix import P, Provider
from adaptix.conversion import (
    allow_unlinked_optional,
    coercer,
    get_converter,
    link,
)

from src.domain.event.base import DomainEvent
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.entity import EntityIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue, MessageTextValue
from src.domain.values.message.media import (
    MediaContentTypeValue,
    MediaDiscordIdValue,
    MediaFilenameDiscordValue,
    MediaUrlValue,
    MessageMediaKind,
    MessageMediaSource,
)
from src.domain.values.reaction.base import EmojiKind, ReactionKeyValue, ReactionType
from src.domain.values.stage.base import (
    StageInstanceDiscordIdValue,
    StageInstanceTopicNameValue,
)
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.webhook import WebhookDiscordIdValue
from src.infra.adapters.inbox_outbox.convertors.contracts import (
    IntegrationEventTypeMap,
)
from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventConversionException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.reaction import ReactionKey


class DomainEventIntegrationEventConvertor:
    _STRING_VALUES: tuple[type, ...] = (
        ChannelDiscordIdValue,
        GuildDiscordIdValue,
        MediaContentTypeValue,
        MediaDiscordIdValue,
        MediaFilenameDiscordValue,
        MediaUrlValue,
        MessageDiscordIdValue,
        MessageTextValue,
        StageInstanceDiscordIdValue,
        StageInstanceTopicNameValue,
        UserDiscordIdValue,
        WebhookDiscordIdValue,
    )

    _VALUE_RECIPE: tuple[Provider, ...] = (
        *(coercer(tp, str, attrgetter("value")) for tp in _STRING_VALUES),
        coercer(EmojiKind, P.ANY, attrgetter("value")),
        coercer(ReactionType, P.ANY, attrgetter("value")),
        coercer(MessageMediaKind, P.ANY, attrgetter("value")),
        coercer(MessageMediaSource, P.ANY, attrgetter("value")),
    )

    _convert_reaction: staticmethod[[ReactionKeyValue], ReactionKey] = staticmethod(
        get_converter(
            src=ReactionKeyValue,
            dst=ReactionKey,
            recipe=_VALUE_RECIPE,
        )
    )

    @staticmethod
    def _convert_snapshot(
        reactions: frozenset[ReactionKeyValue],
    ) -> tuple[ReactionKey, ...]:
        return tuple(
            sorted(
                map(DomainEventIntegrationEventConvertor._convert_reaction, reactions),
                key=attrgetter(
                    "user_discord_id",
                    "emoji_key.kind",
                    "emoji_key.value",
                    "reaction_type",
                ),
            )
        )

    @staticmethod
    def _aggregate_id(value: EntityIdValue) -> str:
        return str(value.value)

    @classmethod
    @cache
    def _get_converter(
        cls,
        src: type[DomainEvent],
        dst: type[BaseIntegrationEvent],
    ) -> Callable[[DomainEvent], BaseIntegrationEvent]:
        return get_converter(
            src=src,
            dst=dst,
            recipe=[
                link(P[src].id, P[dst].event_id),
                link(P[src].created_at, P[dst].accurate_at),
                allow_unlinked_optional(
                    P[dst].event_type
                    | P[dst].event_version
                    | P[dst].source_context
                    | P[dst].aggregate_type
                ),
                coercer(EntityIdValue, str, cls._aggregate_id),
                coercer(AggregateVersion, int | None, attrgetter("value")),
                coercer(
                    frozenset[ReactionKeyValue],
                    tuple[ReactionKey, ...],
                    cls._convert_snapshot,
                ),
                *cls._VALUE_RECIPE,
            ],
        )

    def __init__(self, event_type_map: IntegrationEventTypeMap) -> None:
        self._event_type_map = event_type_map

    def to_integration_event(self, event: DomainEvent) -> BaseIntegrationEvent:
        event_class = self._event_type_map.get_by_domain(type(event))

        try:
            converter = self._get_converter(src=type(event), dst=event_class)

            return converter(event)

        except Exception as err:
            raise IntegrationEventConversionException(event_id=event.id) from err

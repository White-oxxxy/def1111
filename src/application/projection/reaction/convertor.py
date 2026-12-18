from operator import attrgetter

from adaptix import P
from adaptix.conversion import from_param, impl_converter, link, link_function

from src.application.ports.readers.reaction.read_model import (
    ActiveReaction,
    MessageReactions,
    ReactionEvent,
)
from src.application.projection.activity import effective_at
from src.application.projection.reaction.policy import ReactionProjectionPolicy
from src.domain.aggregates.reaction.base import MessageReactionAggregate
from src.domain.event.reaction import (
    EmojiReactionsClearedDomainEvent,
    ReactionAddedDomainEvent,
    ReactionDomainEvent,
    ReactionRemovedDomainEvent,
)
from src.domain.values.reaction.base import (
    EmojiKeyValue,
    EmojiKind,
    ReactionKeyValue,
    ReactionType,
)

_MESSAGE = (
    link(P.guild_discord_id, P.guild_id, coercer=attrgetter("value")),
    link(P.channel_discord_id, P.channel_id, coercer=attrgetter("value")),
    link(P.message_discord_id, P.message_id, coercer=attrgetter("value")),
)


def _actor(event: ReactionDomainEvent) -> str | None:
    if isinstance(event, (ReactionAddedDomainEvent, ReactionRemovedDomainEvent)):
        return event.reaction.user_discord_id.value

    return None


def _reaction_type(event: ReactionDomainEvent) -> ReactionType | None:
    if isinstance(event, (ReactionAddedDomainEvent, ReactionRemovedDomainEvent)):
        return event.reaction.reaction_type

    return None


def _emoji(event: ReactionDomainEvent) -> EmojiKeyValue | None:
    if isinstance(event, (ReactionAddedDomainEvent, ReactionRemovedDomainEvent)):
        return event.reaction.emoji_key
    if isinstance(event, EmojiReactionsClearedDomainEvent):
        return event.emoji

    return None


def _emoji_kind(event: ReactionDomainEvent) -> EmojiKind | None:
    emoji = _emoji(event)
    return emoji.kind if emoji else None


def _emoji_value(event: ReactionDomainEvent) -> str | None:
    emoji = _emoji(event)
    return emoji.value if emoji else None


@impl_converter(
    recipe=[
        link(P.user_discord_id, P.user_id, coercer=attrgetter("value")),
        link(P.emoji_key, P.emoji_kind, coercer=attrgetter("kind")),
        link(P.emoji_key, P.emoji_value, coercer=attrgetter("value")),
    ]
)
def _active(key: ReactionKeyValue) -> ActiveReaction: ...


def _reactions(aggregate: MessageReactionAggregate) -> tuple[ActiveReaction, ...]:
    return tuple(
        map(
            _active,
            sorted(
                aggregate.active,
                key=attrgetter(
                    "user_discord_id.value",
                    "emoji_key.kind",
                    "emoji_key.value",
                    "reaction_type",
                ),
            ),
        )
    )


class ReactionEventConvertor:
    @staticmethod
    @impl_converter(
        recipe=[
            *_MESSAGE,
            link(P.id, P.event_id),
            link_function(effective_at, P.effective_at),
            link_function(ReactionProjectionPolicy.action, P.action),
            link_function(_actor, P.actor_id),
            link_function(_reaction_type, P.reaction_type),
            link_function(_emoji_kind, P.emoji_kind),
            link_function(_emoji_value, P.emoji_value),
        ]
    )
    def from_event(event: ReactionDomainEvent) -> ReactionEvent: ...

    @staticmethod
    @impl_converter(
        recipe=[
            *_MESSAGE,
            link(from_param("aggregate"), P.reactions, coercer=_reactions),
            link(from_param("aggregate"), P.closed, coercer=attrgetter("closed")),
        ]
    )
    def from_aggregate(
        event: ReactionDomainEvent, aggregate: MessageReactionAggregate
    ) -> MessageReactions: ...

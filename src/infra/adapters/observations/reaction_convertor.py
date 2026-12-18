from adaptix import P
from adaptix.conversion import allow_unlinked_optional, coercer, impl_converter, link

from src.application.command.reaction.clear_emoji_reactions.command import (
    ClearEmojiReactionsCommand,
)
from src.application.command.reaction.clear_message_reactions.command import (
    ClearMessageReactionsCommand,
)
from src.application.command.reaction.observe_reaction_added.command import (
    ObserveReactionAddedCommand,
)
from src.application.command.reaction.observe_reaction_removed.command import (
    ObserveReactionRemovedCommand,
)
from src.application.command.reaction.record_reaction_snapshot.command import (
    RecordReactionSnapshotCommand,
)
from src.domain.values.reaction.base import EmojiKind, ReactionKeyValue, ReactionType
from src.domain.values.user import UserDiscordIdValue
from src.infra.adapters.message_broker.integration_events.reaction_observation import (
    EmojiReactionClearObservedIntegrationEvent,
    ObservedReaction,
    ReactionAdditionObservedIntegrationEvent,
    ReactionClearObservedIntegrationEvent,
    ReactionRemovalObservedIntegrationEvent,
    ReactionSnapshotObservedIntegrationEvent,
)

_REACTION = (
    allow_unlinked_optional(P.occurred_at),
    link(
        P[ObservedReaction].user_id,
        P[ReactionKeyValue].user_discord_id,
        coercer=UserDiscordIdValue,
    ),
    coercer(P.ANY, EmojiKind, EmojiKind),
    coercer(P.ANY, ReactionType, ReactionType),
)


@impl_converter(recipe=_REACTION)
def _reaction(item: ObservedReaction) -> ReactionKeyValue: ...


def _snapshot(items: tuple[ObservedReaction, ...]) -> frozenset[ReactionKeyValue]:
    return frozenset(map(_reaction, items))


class ReactionObservationConvertor:
    @staticmethod
    @impl_converter(recipe=_REACTION)
    def from_add(
        event: ReactionAdditionObservedIntegrationEvent,
    ) -> ObserveReactionAddedCommand: ...

    @staticmethod
    @impl_converter(recipe=_REACTION)
    def from_remove(
        event: ReactionRemovalObservedIntegrationEvent,
    ) -> ObserveReactionRemovedCommand: ...

    @staticmethod
    @impl_converter(recipe=_REACTION)
    def from_remove_all(
        event: ReactionClearObservedIntegrationEvent,
    ) -> ClearMessageReactionsCommand: ...

    @staticmethod
    @impl_converter(recipe=_REACTION)
    def from_remove_emoji(
        event: EmojiReactionClearObservedIntegrationEvent,
    ) -> ClearEmojiReactionsCommand: ...

    @staticmethod
    @impl_converter(
        recipe=[*_REACTION, link(P.reactions, P.reactions, coercer=_snapshot)]
    )
    def from_snapshot(
        event: ReactionSnapshotObservedIntegrationEvent,
    ) -> RecordReactionSnapshotCommand: ...

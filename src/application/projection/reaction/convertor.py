from src.application.ports.readers.reaction.read_model import (
    ActiveReaction,
    MessageReactions,
    ReactionEvent,
)
from src.application.projection.reaction.exception import ReactionProjectionException
from src.domain.aggregates.reaction.base import MessageReactionAggregate
from src.domain.event.reaction import (
    EmojiReactionsClearedDomainEvent,
    MessageReactionClosedDomainEvent,
    ReactionAddedDomainEvent,
    ReactionDomainEvent,
    ReactionRemovedDomainEvent,
    ReactionsClearedDomainEvent,
    ReactionStateSnapshotRecordedDomainEvent,
)


class ReactionEventConvertor:
    @staticmethod
    def from_event(event: ReactionDomainEvent) -> ReactionEvent:
        reaction = None
        emoji = None

        match event:
            case ReactionAddedDomainEvent() | ReactionRemovedDomainEvent():
                action = (
                    "ADD" if isinstance(event, ReactionAddedDomainEvent) else "REMOVE"
                )
                reaction = event.reaction
                emoji = reaction.emoji_key
            case EmojiReactionsClearedDomainEvent():
                action = "CLEAR_EMOJI"
                emoji = event.emoji
            case ReactionsClearedDomainEvent():
                action = "CLEAR_ALL"
            case ReactionStateSnapshotRecordedDomainEvent():
                action = "SNAPSHOT"
            case MessageReactionClosedDomainEvent():
                action = "CLOSE"
            case _:
                raise ReactionProjectionException()

        return ReactionEvent(
            event_id=event.id,
            guild_id=event.guild_discord_id.value,
            channel_id=event.channel_discord_id.value,
            message_id=event.message_discord_id.value,
            action=action,
            effective_at=event.effective_at,
            actor_id=reaction.user_discord_id.value if reaction else None,
            emoji_kind=emoji.kind if emoji else None,
            emoji_value=emoji.value if emoji else None,
            reaction_type=reaction.reaction_type if reaction else None,
        )

    @staticmethod
    def from_aggregate(
        aggregate: MessageReactionAggregate,
        event: ReactionDomainEvent,
    ) -> MessageReactions:
        return MessageReactions(
            guild_id=event.guild_discord_id.value,
            channel_id=event.channel_discord_id.value,
            message_id=event.message_discord_id.value,
            closed=aggregate.closed,
            reactions=tuple(
                ActiveReaction(
                    user_id=key.user_discord_id.value,
                    emoji_kind=key.emoji_key.kind,
                    emoji_value=key.emoji_key.value,
                    reaction_type=key.reaction_type,
                )
                for key in sorted(
                    aggregate.active,
                    key=lambda key: (
                        key.user_discord_id.value,
                        key.emoji_key.kind,
                        key.emoji_key.value,
                        key.reaction_type,
                    ),
                )
            ),
        )

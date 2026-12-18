from src.application.projection.reaction.exception import ReactionProjectionException
from src.domain.event.reaction import (
    EmojiReactionsClearedDomainEvent,
    MessageReactionClosedDomainEvent,
    ReactionAddedDomainEvent,
    ReactionDomainEvent,
    ReactionRemovedDomainEvent,
    ReactionsClearedDomainEvent,
    ReactionStateSnapshotRecordedDomainEvent,
)


class ReactionProjectionPolicy:
    @staticmethod
    def action(event: ReactionDomainEvent) -> str:
        match event:
            case ReactionAddedDomainEvent():
                return "ADD"
            case ReactionRemovedDomainEvent():
                return "REMOVE"
            case EmojiReactionsClearedDomainEvent():
                return "CLEAR_EMOJI"
            case ReactionsClearedDomainEvent():
                return "CLEAR_ALL"
            case ReactionStateSnapshotRecordedDomainEvent():
                return "SNAPSHOT"
            case MessageReactionClosedDomainEvent():
                return "CLOSE"
            case _:
                raise ReactionProjectionException()

from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.reaction_observation import (
    EmojiReactionClearObservedIntegrationEvent,
    ReactionAdditionObservedIntegrationEvent,
    ReactionClearObservedIntegrationEvent,
    ReactionObservation,
    ReactionRemovalObservedIntegrationEvent,
    ReactionSnapshotObservedIntegrationEvent,
)
from src.infra.adapters.observations.base import ObservationValidator


class ReactionObservationValidator:
    @staticmethod
    def validate(event: BaseIntegrationEvent) -> None:
        if not isinstance(event, ReactionObservation):
            raise InboxMessageRejectedException(event_id=event.event_id)
        ObservationValidator.validate_metadata(event)

        match event:
            case ReactionAdditionObservedIntegrationEvent(
                event_type="reaction.added", source="gateway"
            ):
                return
            case ReactionRemovalObservedIntegrationEvent(
                event_type="reaction.removed", source="gateway"
            ):
                return
            case ReactionClearObservedIntegrationEvent(
                event_type="reaction.cleared", source="gateway"
            ):
                return
            case EmojiReactionClearObservedIntegrationEvent(
                event_type="reaction.emoji_cleared", source="gateway"
            ):
                return
            case ReactionSnapshotObservedIntegrationEvent(
                event_type="reaction.snapshot", source="reconciliation", complete=True
            ):
                if len(set(event.reactions)) == len(event.reactions):
                    return

        raise InboxMessageRejectedException(event_id=event.event_id)

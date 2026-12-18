from dataclasses import dataclass

from src.application.command.reaction.clear_emoji_reactions.command import (
    ClearEmojiReactionsCommand,
)
from src.application.command.reaction.clear_message_reactions.command import (
    ClearMessageReactionsCommand,
)
from src.application.command.reaction.exception import CommandHandlerReactionException
from src.application.command.reaction.observe_reaction_added.command import (
    ObserveReactionAddedCommand,
)
from src.application.command.reaction.observe_reaction_removed.command import (
    ObserveReactionRemovedCommand,
)
from src.application.command.reaction.record_reaction_snapshot.command import (
    RecordReactionSnapshotCommand,
)
from src.domain.values.reaction.exception import ReactionValueException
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
    ReactionRemovalObservedIntegrationEvent,
    ReactionSnapshotObservedIntegrationEvent,
)
from src.infra.adapters.observations.reaction_convertor import (
    ReactionObservationConvertor,
)
from src.infra.adapters.observations.reaction_validator import (
    ReactionObservationValidator,
)

type ReactionCommand = (
    ObserveReactionAddedCommand
    | ObserveReactionRemovedCommand
    | ClearMessageReactionsCommand
    | ClearEmojiReactionsCommand
    | RecordReactionSnapshotCommand
)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ReactionCommandFactory:
    _validator: ReactionObservationValidator
    _convertor: ReactionObservationConvertor

    def to_command(self, event: BaseIntegrationEvent) -> ReactionCommand:
        self._validator.validate(event)
        try:
            match event:
                case ReactionAdditionObservedIntegrationEvent():
                    return self._convertor.from_add(event)
                case ReactionRemovalObservedIntegrationEvent():
                    return self._convertor.from_remove(event)
                case ReactionClearObservedIntegrationEvent():
                    return self._convertor.from_remove_all(event)
                case EmojiReactionClearObservedIntegrationEvent():
                    return self._convertor.from_remove_emoji(event)
                case ReactionSnapshotObservedIntegrationEvent():
                    return self._convertor.from_snapshot(event)
                case _:
                    raise InboxMessageRejectedException(event_id=event.event_id)
        except (
            CommandHandlerReactionException,
            ReactionValueException,
            ValueError,
        ) as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

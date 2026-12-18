from dataclasses import dataclass

from src.application.command.reaction.clear_emoji_reactions.command import (
    ClearEmojiReactionsCommand,
)
from src.application.command.reaction.clear_emoji_reactions.handler import (
    ClearEmojiReactionsCommandHandler,
)
from src.application.command.reaction.clear_message_reactions.command import (
    ClearMessageReactionsCommand,
)
from src.application.command.reaction.clear_message_reactions.handler import (
    ClearMessageReactionsCommandHandler,
)
from src.application.command.reaction.exception import CommandHandlerReactionException
from src.application.command.reaction.observe_reaction_added.command import (
    ObserveReactionAddedCommand,
)
from src.application.command.reaction.observe_reaction_added.handler import (
    ObserveReactionAddedCommandHandler,
)
from src.application.command.reaction.observe_reaction_removed.command import (
    ObserveReactionRemovedCommand,
)
from src.application.command.reaction.observe_reaction_removed.handler import (
    ObserveReactionRemovedCommandHandler,
)
from src.application.command.reaction.record_reaction_snapshot.command import (
    RecordReactionSnapshotCommand,
)
from src.application.command.reaction.record_reaction_snapshot.handler import (
    RecordReactionSnapshotCommandHandler,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.observations.reaction_factory import ReactionCommandFactory


@dataclass(
    slots=True,
    kw_only=True,
)
class ReactionObservedHandler:
    _factory: ReactionCommandFactory
    _added: ObserveReactionAddedCommandHandler
    _removed: ObserveReactionRemovedCommandHandler
    _cleared: ClearMessageReactionsCommandHandler
    _emoji_cleared: ClearEmojiReactionsCommandHandler
    _snapshot: RecordReactionSnapshotCommandHandler

    async def handle(self, event: BaseIntegrationEvent) -> None:
        command = self._factory.to_command(event)
        try:
            match command:
                case ObserveReactionAddedCommand():
                    await self._added.handle(command)
                case ObserveReactionRemovedCommand():
                    await self._removed.handle(command)
                case ClearMessageReactionsCommand():
                    await self._cleared.handle(command)
                case ClearEmojiReactionsCommand():
                    await self._emoji_cleared.handle(command)
                case RecordReactionSnapshotCommand():
                    await self._snapshot.handle(command)
        except CommandHandlerReactionException as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

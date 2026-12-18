from dataclasses import dataclass

from src.application.command.message.exception import CommandHandlerMessageException
from src.application.command.message.import_message.command import ImportMessageCommand
from src.application.command.message.import_message.handler import (
    ImportMessageCommandHandler,
)
from src.application.command.message.observe_message_created.command import (
    ObserveMessageCreatedCommand,
)
from src.application.command.message.observe_message_created.handler import (
    ObserveMessageCreatedCommandHandler,
)
from src.application.command.message.observe_message_deleted.command import (
    ObserveMessageDeletedCommand,
)
from src.application.command.message.observe_message_deleted.handler import (
    ObserveMessageDeletedCommandHandler,
)
from src.application.command.message.observe_message_edited.command import (
    ObserveMessageEditedCommand,
)
from src.application.command.message.observe_message_edited.handler import (
    ObserveMessageEditedCommandHandler,
)
from src.application.command.message.observe_messages_bulk_deleted.command import (
    ObserveMessagesBulkDeletedCommand,
)
from src.application.command.message.observe_messages_bulk_deleted.handler import (
    ObserveMessagesBulkDeletedCommandHandler,
)
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.observations.factory import MessageCommandFactory


@dataclass(
    slots=True,
    kw_only=True,
)
class MessageObservedHandler:
    _factory: MessageCommandFactory
    _created: ObserveMessageCreatedCommandHandler
    _import: ImportMessageCommandHandler
    _edited: ObserveMessageEditedCommandHandler
    _deleted: ObserveMessageDeletedCommandHandler
    _bulk_deleted: ObserveMessagesBulkDeletedCommandHandler

    async def handle(self, event: BaseIntegrationEvent) -> None:
        command = self._factory.to_command(event)
        try:
            match command:
                case ObserveMessageCreatedCommand():
                    await self._created.handle(command)
                case ImportMessageCommand():
                    await self._import.handle(command)
                case ObserveMessageEditedCommand():
                    await self._edited.handle(command)
                case ObserveMessageDeletedCommand():
                    await self._deleted.handle(command)
                case ObserveMessagesBulkDeletedCommand():
                    await self._bulk_deleted.handle(command)
        except CommandHandlerMessageException as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

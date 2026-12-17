from dishka import Provider, Scope, provide

from src.application.command.message.import_message.handler import (
    ImportMessageCommandHandler,
)
from src.application.command.message.observe_message_created.handler import (
    ObserveMessageCreatedCommandHandler,
)
from src.application.command.message.observe_message_deleted.handler import (
    ObserveMessageDeletedCommandHandler,
)
from src.application.command.message.observe_message_edited.handler import (
    ObserveMessageEditedCommandHandler,
)


class CommandsProvider(Provider):
    observe_message_created = provide(
        ObserveMessageCreatedCommandHandler,
        scope=Scope.REQUEST,
    )
    import_message = provide(
        ImportMessageCommandHandler,
        scope=Scope.REQUEST,
    )
    observe_message_edited = provide(
        ObserveMessageEditedCommandHandler,
        scope=Scope.REQUEST,
    )
    observe_message_deleted = provide(
        ObserveMessageDeletedCommandHandler,
        scope=Scope.REQUEST,
    )

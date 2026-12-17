from dishka import Provider, Scope, provide

from src.application.command.message.import_message.handler import (
    ImportMessageCommandHandler,
)
from src.application.command.message.observe_message_created.handler import (
    ObserveMessageCreatedCommandHandler,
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

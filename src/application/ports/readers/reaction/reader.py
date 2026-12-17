from abc import abstractmethod

from src.application.ports.readers.base import Reader
from src.application.ports.readers.reaction.query import (
    ActiveReactionsQuery,
    ReactionHistoryQuery,
)
from src.application.ports.readers.reaction.read_model import (
    MessageReactions,
    ReactionEvent,
)
from src.application.ports.readers.read_model import Page


class ReactionReader(Reader):
    @abstractmethod
    async def read_history(
        self, query: ReactionHistoryQuery
    ) -> Page[ReactionEvent]: ...

    @abstractmethod
    async def read_active(
        self, query: ActiveReactionsQuery
    ) -> MessageReactions | None: ...

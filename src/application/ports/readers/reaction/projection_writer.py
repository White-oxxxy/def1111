from abc import ABC, abstractmethod

from src.application.ports.readers.reaction.read_model import (
    MessageReactions,
    ReactionEvent,
)


class ReactionProjectionWriter(ABC):
    @abstractmethod
    async def save_history(self, item: ReactionEvent, *, version: int) -> None: ...

    @abstractmethod
    async def save_active(self, item: MessageReactions, *, version: int) -> None: ...

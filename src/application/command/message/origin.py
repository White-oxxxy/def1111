from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from src.application.command.exception import CommandHandlerException
from src.application.command.message.streams import MessageStreamHandler
from src.application.command.observation import ObservationCommand, aware, valid_id
from src.domain.factories.message import MessageEventFactory
from src.domain.values.message.base import MessageContentValue


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageOriginCommand(ObservationCommand):
    source: Literal["gateway", "history"]
    channel_id: str
    message_id: str
    sent_at: datetime
    edited_at: datetime | None = None
    author_id: str | None = None
    webhook_id: str | None = None
    message_type: int | None = None
    author_is_bot: bool | None = None
    content: MessageContentValue | None = field(default=None, repr=False)

    def _validate_origin(self, error: type[CommandHandlerException]) -> None:
        self._validate_observation(error, self.channel_id, self.message_id)

        if (
            not aware(self.sent_at)
            or (
                self.edited_at is not None
                and (not aware(self.edited_at) or self.edited_at < self.sent_at)
            )
            or (self.author_id is not None and not valid_id(self.author_id))
            or (self.webhook_id is not None and not valid_id(self.webhook_id))
            or (
                self.content is not None
                and not isinstance(self.content, MessageContentValue)
            )
        ):
            raise error()


@dataclass(
    slots=True,
    kw_only=True,
)
class MessageOriginHandler[T: MessageOriginCommand](MessageStreamHandler[T]):
    async def _record_origin(
        self, command: T, *, conflict: type[CommandHandlerException]
    ) -> bool:
        message = await self._load_message(
            guild_id=command.guild_id,
            channel_id=command.channel_id,
            message_id=command.message_id,
            conflict=conflict,
        )
        event = MessageEventFactory.origin(
            aggregate_id=message.id,
            guild_id=command.guild_id,
            channel_id=command.channel_id,
            message_id=command.message_id,
            observed_at=command.observed_at,
            occurred_at=command.occurred_at,
            author_id=command.author_id,
            webhook_id=command.webhook_id,
            content=command.content,
            message_type=command.message_type,
            author_is_bot=command.author_is_bot,
            sent_at=command.sent_at,
            edited_at=command.edited_at,
            from_history=command.source == "history",
        )
        message.observe(event)
        return await self._save_and_publish(command.observation_id, message)

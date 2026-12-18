from dataclasses import dataclass, field
from datetime import datetime

from src.application.command.exception import CommandHandlerException
from src.application.command.observation import ObservationCommand, aware, valid_id
from src.domain.values.message.base import MessageContentValue


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class MessageOriginCommand(ObservationCommand):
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

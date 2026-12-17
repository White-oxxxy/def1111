from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal
from uuid import UUID

from src.application.command.base import BaseCommand
from src.application.command.message.observe_message_created.exception import (
    InvalidObservationException,
)
from src.domain.values.message.base import MessageContentValue


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObserveMessageCreatedCommand(BaseCommand):
    observation_id: UUID
    guild_id: str
    channel_id: str
    message_id: str
    observed_at: datetime
    sent_at: datetime
    source: Literal["gateway"] = "gateway"
    occurred_at: datetime | None = None
    edited_at: datetime | None = None
    author_id: str | None = None
    webhook_id: str | None = None
    content: MessageContentValue | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.source != "gateway" or not isinstance(self.observation_id, UUID):
            raise InvalidObservationException()

        identifiers = (self.guild_id, self.channel_id, self.message_id)
        if any(
            not isinstance(value, str) or not value.strip() for value in identifiers
        ):
            raise InvalidObservationException()

        for value in (self.author_id, self.webhook_id):
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise InvalidObservationException()

        for timestamp in (self.observed_at, self.sent_at):
            if not isinstance(timestamp, datetime) or timestamp.utcoffset() is None:
                raise InvalidObservationException()

        for timestamp in (self.occurred_at, self.edited_at):
            if timestamp is not None and (
                not isinstance(timestamp, datetime) or timestamp.utcoffset() is None
            ):
                raise InvalidObservationException()

        if self.edited_at is not None and self.edited_at < self.sent_at:
            raise InvalidObservationException()

        if self.content is not None and not isinstance(
            self.content, MessageContentValue
        ):
            raise InvalidObservationException()

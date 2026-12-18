from typing import TYPE_CHECKING

from src.domain.aggregates.activity.exception import (
    ActivitysEventsBelongToDifferentStreamsException,
)
from src.domain.aggregates.message.exception import (
    DifferentMessagesChannelIdException,
    DifferentMessagesEventsException,
    DifferentMessagesGuildIdException,
)
from src.domain.event.message import MessageDomainEvent

if TYPE_CHECKING:
    from src.domain.aggregates.message.base import MessageAggregate


class MessageObservationValidator:
    @staticmethod
    def validate(message: MessageAggregate, event: MessageDomainEvent) -> None:
        if message.id != event.aggregate_id:
            raise ActivitysEventsBelongToDifferentStreamsException()

        if (
            message.guild_discord_id is not None
            and message.guild_discord_id != event.guild_discord_id
        ):
            raise DifferentMessagesGuildIdException()

        if (
            message.channel_discord_id is not None
            and message.channel_discord_id != event.channel_discord_id
        ):
            raise DifferentMessagesChannelIdException()

        if (
            message.message_discord_id is not None
            and message.message_discord_id != event.message_discord_id
        ):
            raise DifferentMessagesEventsException()

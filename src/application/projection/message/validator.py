from src.application.ports.readers.message_feed.exception import (
    InvalidMessageProjectionException,
)
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.base import DomainEvent
from src.domain.event.message import MessageDomainEvent


class MessageProjectionValidator:
    @staticmethod
    def validate(aggregate: MessageAggregate, event: DomainEvent) -> MessageDomainEvent:
        if (
            not isinstance(event, MessageDomainEvent)
            or aggregate.id != event.aggregate_id
            or aggregate.guild_discord_id != event.guild_discord_id
            or aggregate.message_discord_id != event.message_discord_id
            or aggregate.channel_discord_id != event.channel_discord_id
        ):
            raise InvalidMessageProjectionException()

        return event

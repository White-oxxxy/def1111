from datetime import datetime
from operator import attrgetter

from adaptix import P
from adaptix.conversion import impl_converter, link, link_function

from src.application.ports.readers.activity_timeline.read_model import (
    ActivityEvent,
)
from src.application.projection.activity_policy import ActivityProjectionPolicy
from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.message import (
    MessageDomainEvent,
    MessageOriginRecordedDomainEvent,
)
from src.domain.event.reaction import (
    ReactionDomainEvent,
)


def effective_at(event: ActivityDomainEvent) -> datetime:
    return event.effective_at


def _message_id(event: ActivityDomainEvent) -> str | None:
    if isinstance(event, (MessageDomainEvent, ReactionDomainEvent)):
        return event.message_discord_id.value

    return None


def _webhook_id(event: ActivityDomainEvent) -> str | None:
    if isinstance(event, MessageOriginRecordedDomainEvent) and event.webhook_discord_id:
        return event.webhook_discord_id.value

    return None


class ActivityEventConvertor:
    @staticmethod
    @impl_converter(
        recipe=[
            link(P.id, P.event_id),
            link(P.guild_discord_id, P.guild_id, coercer=attrgetter("value")),
            link(P.type, P.event_type, coercer=attrgetter("value")),
            link_function(effective_at, P.effective_at),
            link_function(_message_id, P.message_id),
            link_function(_webhook_id, P.webhook_id),
            link_function(ActivityProjectionPolicy.channel_id, P.channel_id),
            link_function(ActivityProjectionPolicy.participants, P.participants),
        ]
    )
    def from_event(event: ActivityDomainEvent) -> ActivityEvent: ...

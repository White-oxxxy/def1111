from src.application.ports.readers.activity_timeline.read_model import (
    ActivityEvent,
    ActivityParticipant,
)
from src.application.projection.exception import ProjectionException
from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.message import (
    MessageDeletedDomainEvent,
    MessageDomainEvent,
    MessageEditedDomainEvent,
    MessageOriginRecordedDomainEvent,
)
from src.domain.event.reaction import (
    ReactionAddedDomainEvent,
    ReactionDomainEvent,
    ReactionRemovedDomainEvent,
)
from src.domain.event.stage import StageInstanceDomainEvent
from src.domain.event.voice import (
    ConnectedVoiceStateRecordedDomainEvent,
    VoiceChannelLeftDomainEvent,
    VoiceChannelObservationInterruptedDomainEvent,
    VoiceDomainEvent,
    VoiceStateRecordedDomainEvent,
)


class ActivityEventConvertor:
    @staticmethod
    def from_event(event: ActivityDomainEvent) -> ActivityEvent:
        match event:
            case (
                VoiceChannelLeftDomainEvent()
                | VoiceChannelObservationInterruptedDomainEvent()
            ):
                channel = event.previous_channel_discord_id
            case (
                MessageDomainEvent()
                | ReactionDomainEvent()
                | StageInstanceDomainEvent()
                | VoiceStateRecordedDomainEvent()
                | ConnectedVoiceStateRecordedDomainEvent()
            ):
                channel = event.channel_discord_id
            case _:
                raise ProjectionException()

        message_id = None
        webhook_id = None

        if isinstance(event, (MessageDomainEvent, ReactionDomainEvent)):
            message_id = event.message_discord_id.value

        if (
            isinstance(event, MessageOriginRecordedDomainEvent)
            and event.webhook_discord_id
        ):
            webhook_id = event.webhook_discord_id.value

        return ActivityEvent(
            event_id=event.id,
            guild_id=event.guild_discord_id.value,
            channel_id=channel.value if channel else None,
            event_type=event.type.value,
            observed_at=event.observed_at,
            occurred_at=event.occurred_at,
            effective_at=event.effective_at,
            message_id=message_id,
            webhook_id=webhook_id,
            participants=ActivityEventConvertor._participants(event),
        )

    @staticmethod
    def _participants(event: ActivityDomainEvent) -> tuple[ActivityParticipant, ...]:
        participants: list[ActivityParticipant] = []

        def add(user_id: str, role: str) -> None:
            participants.append(ActivityParticipant(user_id=user_id, role=role))

        match event:
            case MessageOriginRecordedDomainEvent():
                if event.author_discord_id and not event.webhook_discord_id:
                    add(event.author_discord_id.value, "AUTHOR")
            case MessageDeletedDomainEvent() | MessageEditedDomainEvent():
                if event.author_discord_id:
                    add(event.author_discord_id.value, "MESSAGE_AUTHOR")
            case ReactionAddedDomainEvent() | ReactionRemovedDomainEvent():
                add(event.reaction.user_discord_id.value, "ACTOR")

                if (
                    isinstance(event, ReactionAddedDomainEvent)
                    and event.message_author_discord_id
                ):
                    add(event.message_author_discord_id.value, "MESSAGE_AUTHOR")
            case VoiceDomainEvent():
                add(event.user_discord_id.value, "SUBJECT")
            case _:
                return ()

        return tuple(participants)

from src.application.ports.readers.activity_timeline.read_model import (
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


class ActivityProjectionPolicy:
    @staticmethod
    def channel_id(event: ActivityDomainEvent) -> str | None:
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

        return channel.value if channel else None

    @staticmethod
    def participants(event: ActivityDomainEvent) -> tuple[ActivityParticipant, ...]:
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

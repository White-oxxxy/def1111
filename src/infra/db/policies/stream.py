from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.message import MessageDomainEvent
from src.domain.event.reaction import ReactionDomainEvent
from src.domain.event.stage import StageInstanceDomainEvent
from src.domain.event.voice import VoiceDomainEvent
from src.domain.event_store.base import AggregateType, StreamKey
from src.infra.db.exception import ModelConversionException


class StreamKeyPolicy:
    @staticmethod
    def for_event(event: ActivityDomainEvent) -> StreamKey:
        match event:
            case MessageDomainEvent():
                aggregate_type = AggregateType.MESSAGE
                entity_id = event.message_discord_id.value
            case ReactionDomainEvent():
                aggregate_type = AggregateType.REACTIONS
                entity_id = event.message_discord_id.value
            case VoiceDomainEvent():
                aggregate_type = AggregateType.VOICE
                entity_id = event.user_discord_id.value
            case StageInstanceDomainEvent():
                aggregate_type = AggregateType.STAGE
                entity_id = event.stage_instance_discord_id.value
            case _:
                raise ModelConversionException()

        return StreamKey(
            aggregate_type=aggregate_type,
            guild_id=event.guild_discord_id.value,
            entity_id=entity_id,
        )

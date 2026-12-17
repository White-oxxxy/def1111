import json

from adaptix.conversion import coercer

from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.message import MessageDomainEvent
from src.domain.event.reaction import ReactionDomainEvent
from src.domain.event.stage import StageInstanceDomainEvent
from src.domain.event.voice import VoiceDomainEvent
from src.infra.db.convertors.base import model_converter
from src.infra.db.dto.event_store import AggregateStreamDTO
from src.infra.db.exception import ModelConversionException
from src.infra.db.models.event_store import AggregateStreamModel


def _encode_key(key: tuple[str, str]) -> str:
    return json.dumps(key, separators=(",", ":"), ensure_ascii=False)


def _decode_key(value: str) -> tuple[str, str]:
    try:
        key = json.loads(value)

    except json.JSONDecodeError as err:
        raise ModelConversionException() from err

    if (
        not isinstance(key, list)
        or len(key) != 2
        or not all(isinstance(part, str) for part in key)
    ):
        raise ModelConversionException()

    return key[0], key[1]


class AggregateStreamModelConvertor:
    to_orm = model_converter(
        AggregateStreamDTO,
        AggregateStreamModel,
        recipe=[coercer(tuple[str, str], str, _encode_key)],
    )
    from_orm = model_converter(
        AggregateStreamModel,
        AggregateStreamDTO,
        recipe=[coercer(str, tuple[str, str], _decode_key)],
    )

    @staticmethod
    def from_event(event: ActivityDomainEvent) -> AggregateStreamModel:
        match event:
            case MessageDomainEvent():
                aggregate_type = "Message"
                entity_id = event.message_discord_id.value
            case ReactionDomainEvent():
                aggregate_type = "MessageReactions"
                entity_id = event.message_discord_id.value
            case VoiceDomainEvent():
                aggregate_type = "MemberVoicePresence"
                entity_id = event.user_discord_id.value
            case StageInstanceDomainEvent():
                aggregate_type = "StageInstance"
                entity_id = event.stage_instance_discord_id.value
            case _:
                raise ModelConversionException()

        return AggregateStreamModelConvertor.to_orm(
            AggregateStreamDTO(
                aggregate_id=event.aggregate_id.value,
                aggregate_type=aggregate_type,
                stream_key=(event.guild_discord_id.value, entity_id),
                current_version=event.aggregate_version.value,
                created_at=event.created_at,
                updated_at=event.created_at,
            )
        )

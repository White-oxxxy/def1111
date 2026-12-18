import json
from operator import attrgetter

from adaptix import P, Retort
from adaptix.conversion import coercer, from_param, impl_converter, link
from adaptix.load_error import LoadError

from src.domain.event.activity import ActivityDomainEvent
from src.domain.event_store.base import StreamKey
from src.infra.db.convertors.base import model_converter
from src.infra.db.dto.event_store import AggregateStreamDTO
from src.infra.db.exception import ModelConversionException
from src.infra.db.models.event_store import AggregateStreamModel
from src.infra.db.policies.stream import StreamKeyPolicy


def _encode_key(key: tuple[str, str]) -> str:
    return json.dumps(key, separators=(",", ":"), ensure_ascii=False)


_key_loader = Retort().get_loader(tuple[str, str])


def _decode_key(value: str) -> tuple[str, str]:
    try:
        return _key_loader(json.loads(value))
    except (json.JSONDecodeError, LoadError) as err:
        raise ModelConversionException() from err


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
    def encode_key(key: StreamKey) -> str:
        return _encode_key((key.guild_id, key.entity_id))

    @staticmethod
    @impl_converter(
        recipe=[
            link(P.aggregate_id, P.aggregate_id, coercer=attrgetter("value")),
            link(P.aggregate_version, P.current_version, coercer=attrgetter("value")),
            link(P.created_at, P.updated_at),
            link(
                from_param("key"),
                P.aggregate_type,
                coercer=attrgetter("aggregate_type.value"),
            ),
            link(
                from_param("key"),
                P.stream_key,
                coercer=lambda key: (key.guild_id, key.entity_id),
            ),
        ]
    )
    def _to_dto(event: ActivityDomainEvent, key: StreamKey) -> AggregateStreamDTO: ...

    @classmethod
    def from_event(cls, event: ActivityDomainEvent) -> AggregateStreamModel:
        return cls.to_orm(cls._to_dto(event, StreamKeyPolicy.for_event(event)))

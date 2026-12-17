import json
from uuid import uuid4

import pytest
from dishka import AsyncContainer

from src.domain.aggregates.base import Aggregate
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.aggregates.reaction.base import MessageReactionAggregate
from src.domain.aggregates.stage.base import StageInstanceAggregate
from src.domain.aggregates.voice.base import VoiceAggregate
from src.domain.event.activity import ActivityDomainEvent
from src.domain.event.base import DomainEvent
from src.domain.event.event import EventDeletedEvent
from src.domain.event.message import MessageCreatedDomainEvent
from src.domain.event.reaction import ReactionAddedDomainEvent
from src.domain.event.stage import StageInstanceStartedDomainEvent
from src.domain.event.voice import VoiceChannelJoinedDomainEvent
from src.domain.values.aggregate import AggregateVersion
from src.infra.adapters.event_store.exception import EventNotRegisteredException
from src.infra.convertors.activity import ActivityEventConvertor
from src.infra.db.convertors.contracts import (
    ACTIVITY_EVENTS,
    create_domain_event_type_map,
)
from src.infra.db.convertors.domain_event import DomainEventModelConvertor
from src.infra.db.convertors.event_store import AggregateStreamModelConvertor
from src.infra.db.exception import DomainEventConversionException
from tests.factories.events import make_event


@pytest.mark.parametrize("event_class", (*ACTIVITY_EVENTS, EventDeletedEvent))
async def test_domain_event_round_trip(
    container: AsyncContainer,
    event_class: type[DomainEvent],
) -> None:
    convertor = await container.get(DomainEventModelConvertor)
    event = make_event(event_class)
    observation_id = uuid4()
    model = convertor.to_orm(event, observation_id=observation_id)

    assert model.observation_id == observation_id
    assert model.aggregate_version == 17
    assert model.schema_version == 1
    assert not {
        "aggregate_id",
        "aggregate_version",
        "id",
        "created_at",
        "type",
        "version",
    }.intersection(model.payload)
    model.payload = json.loads(json.dumps(model.payload))
    assert convertor.from_orm(model) == event

    if isinstance(event, ActivityDomainEvent):
        activity = ActivityEventConvertor.from_event(event)
        assert activity.event_id == event.id
        assert activity.effective_at == event.effective_at


def test_event_metadata_and_schema_validation() -> None:
    convertor = DomainEventModelConvertor(create_domain_event_type_map())
    model = convertor.to_orm(make_event(MessageCreatedDomainEvent))
    model.schema_version = 2

    with pytest.raises(EventNotRegisteredException):
        convertor.from_orm(model)

    model.schema_version = 1
    model.payload["aggregate_version"] = 42

    with pytest.raises(DomainEventConversionException):
        convertor.from_orm(model)

    model.payload = {}

    with pytest.raises(DomainEventConversionException):
        convertor.from_orm(model)


@pytest.mark.parametrize(
    ("event_type", "aggregate_type", "entity_id"),
    [
        (MessageCreatedDomainEvent, "Message", "44"),
        (ReactionAddedDomainEvent, "MessageReactions", "44"),
        (VoiceChannelJoinedDomainEvent, "MemberVoicePresence", "77"),
        (StageInstanceStartedDomainEvent, "StageInstance", "99"),
    ],
)
def test_stream_keys(
    event_type: type[ActivityDomainEvent],
    aggregate_type: str,
    entity_id: str,
) -> None:
    event = make_event(event_type)
    convertor = AggregateStreamModelConvertor()
    stream = convertor.from_event(event)

    assert stream.aggregate_type == aggregate_type
    assert stream.stream_key == f'["11","{entity_id}"]'
    assert convertor.from_orm(stream).stream_key == ("11", entity_id)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("guild_discord_id", 123),
        ("observed_at", "2026-01-01T10:00:00"),
        ("unknown", "unexpected"),
    ],
)
def test_invalid_payload(key: str, value: object) -> None:
    convertor = DomainEventModelConvertor(create_domain_event_type_map())
    model = convertor.to_orm(make_event(MessageCreatedDomainEvent))
    model.payload[key] = value

    with pytest.raises(DomainEventConversionException):
        convertor.from_orm(model)


@pytest.mark.parametrize(
    ("aggregate_type", "event_type"),
    [
        (MessageAggregate, MessageCreatedDomainEvent),
        (MessageReactionAggregate, ReactionAddedDomainEvent),
        (VoiceAggregate, VoiceChannelJoinedDomainEvent),
        (StageInstanceAggregate, StageInstanceStartedDomainEvent),
    ],
)
def test_rehydrate(
    aggregate_type: type[Aggregate],
    event_type: type[ActivityDomainEvent],
) -> None:
    convertor = DomainEventModelConvertor(create_domain_event_type_map())
    event = make_event(event_type)
    event.aggregate_version = AggregateVersion(1)
    restored = convertor.from_orm(convertor.to_orm(event))
    aggregate = aggregate_type.rehydrate([restored])

    assert aggregate.id == event.aggregate_id
    assert (
        aggregate.current_version == aggregate.loaded_version == event.aggregate_version
    )
    assert not aggregate.pull_events()

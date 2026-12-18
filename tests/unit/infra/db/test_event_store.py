import json
from uuid import uuid4

import pytest

from src.application.projection.activity import ActivityEventConvertor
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
from src.domain.event_store.exception import EventNotRegisteredException
from src.domain.values.aggregate import AggregateVersion
from src.infra.adapters.event_store.mapper import DomainEventModelMapper
from src.infra.db.convertors.contracts import (
    ACTIVITY_EVENTS,
)
from src.infra.db.convertors.event_store import AggregateStreamModelConvertor
from src.infra.db.exception import (
    DomainEventConversionException,
    ModelConversionException,
)
from tests.factories.events import make_event


@pytest.mark.parametrize("event_class", (*ACTIVITY_EVENTS, EventDeletedEvent))
async def test_domain_event_round_trip(
    event_models: DomainEventModelMapper,
    event_class: type[DomainEvent],
) -> None:
    event = make_event(event_class)
    observation_id = uuid4()
    model = event_models.to_orm(event, observation_id=observation_id)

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
    assert event_models.from_orm(model) == event

    if isinstance(event, ActivityDomainEvent):
        activity = ActivityEventConvertor.from_event(event)
        assert activity.event_id == event.id
        assert activity.effective_at == event.effective_at


def test_event_metadata_and_schema_validation(
    event_models: DomainEventModelMapper,
) -> None:
    model = event_models.to_orm(make_event(MessageCreatedDomainEvent))
    model.schema_version = 2

    with pytest.raises(EventNotRegisteredException):
        event_models.from_orm(model)

    model.schema_version = 1
    model.payload["aggregate_version"] = 42

    with pytest.raises(DomainEventConversionException):
        event_models.from_orm(model)

    model.payload = {}

    with pytest.raises(DomainEventConversionException):
        event_models.from_orm(model)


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
def test_invalid_payload(
    key: str, value: object, event_models: DomainEventModelMapper
) -> None:
    model = event_models.to_orm(make_event(MessageCreatedDomainEvent))
    model.payload[key] = value

    with pytest.raises(DomainEventConversionException):
        event_models.from_orm(model)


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
    event_models: DomainEventModelMapper,
    aggregate_type: type[Aggregate],
    event_type: type[ActivityDomainEvent],
) -> None:
    event = make_event(event_type)
    event.aggregate_version = AggregateVersion(1)
    restored = event_models.from_orm(event_models.to_orm(event))
    aggregate = aggregate_type.rehydrate([restored])

    assert aggregate.id == event.aggregate_id
    assert (
        aggregate.current_version == aggregate.loaded_version == event.aggregate_version
    )
    assert not aggregate.pull_events()


@pytest.mark.parametrize("key", ['["1"]', '["1", "2", "3"]', '[1, "2"]', "invalid"])
def test_invalid_stream_key(key: str) -> None:
    stream = AggregateStreamModelConvertor.from_event(
        make_event(MessageCreatedDomainEvent)
    )
    stream.stream_key = key
    with pytest.raises(ModelConversionException):
        AggregateStreamModelConvertor.from_orm(stream)


def test_legacy_message_without_author_metadata(
    event_models: DomainEventModelMapper,
) -> None:
    model = event_models.to_orm(make_event(MessageCreatedDomainEvent))
    model.payload = {
        "guild_discord_id": "legacy-guild",
        "channel_discord_id": "22",
        "message_discord_id": "33",
        "observed_at": "2026-01-02T00:00:00+00:00",
        "sent_at": "2026-01-01T00:00:00+00:00",
        "content": {"text": "", "media": []},
    }
    restored = event_models.from_orm(model)
    assert isinstance(restored, MessageCreatedDomainEvent)
    assert restored.guild_discord_id.value == "legacy-guild"
    assert restored.message_type is restored.author_is_bot is None
    assert restored.content is not None and restored.content.text is not None
    assert restored.content.text.value == "" and restored.content.media == ()

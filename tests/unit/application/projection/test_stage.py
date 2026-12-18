import pytest

from src.application.projection.stage.convertor import StageInstanceConvertor
from src.application.projection.stage.exception import StageProjectionException
from src.application.projection.stage.validator import StageProjectionValidator
from src.domain.aggregates.stage.base import StageInstanceAggregate
from src.domain.event.stage import (
    StageInstanceEndedDomainEvent,
    StageInstanceStartedDomainEvent,
)
from src.domain.values.channel import ChannelDiscordIdValue
from tests.factories.events import make_event


def test_stage_end_uses_topic_from_history() -> None:
    started = make_event(StageInstanceStartedDomainEvent)
    ended = make_event(StageInstanceEndedDomainEvent)
    ended.aggregate_id = started.aggregate_id
    aggregate = StageInstanceAggregate(id=started.aggregate_id)
    aggregate.observe(started)
    aggregate.observe(ended)
    latest = StageProjectionValidator.validate(aggregate, ended)
    model = StageInstanceConvertor.from_aggregate(latest, aggregate)
    assert model.topic == started.topic.value
    assert model.ended_at == ended.effective_at
    assert model.aggregate_id == started.aggregate_id.value

    ended.channel_discord_id = ChannelDiscordIdValue("5555")
    with pytest.raises(StageProjectionException):
        StageProjectionValidator.validate(aggregate, ended)

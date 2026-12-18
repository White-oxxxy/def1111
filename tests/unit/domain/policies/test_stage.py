from dataclasses import replace
from datetime import timedelta

import pytest

from src.domain.aggregates.stage.base import StageInstanceAggregate
from src.domain.event.stage import (
    StageInstanceDiscoveredDomainEvent,
    StageInstanceEndedDomainEvent,
    StageInstanceStartedDomainEvent,
    StageTopicChangedDomainEvent,
)
from src.domain.values.stage.base import StageInstanceTopicNameValue
from tests.factories.events import make_event


@pytest.mark.parametrize("offset", [None, 1, 0, -1])
def test_late_start_needs_confirmed_time_at_or_before_end(offset: int | None) -> None:
    ended = make_event(StageInstanceEndedDomainEvent)
    stage = StageInstanceAggregate(id=ended.aggregate_id)
    stage.observe(ended)
    stage.pull_events()
    start = replace(
        make_event(StageInstanceStartedDomainEvent),
        aggregate_id=stage.id,
        occurred_at=ended.effective_at + timedelta(seconds=offset)
        if offset is not None
        else None,
    )
    stage.observe(start)
    if offset is not None and offset <= 0:
        assert stage.started_at == start.occurred_at
        assert stage.pull_events() == [start]
    else:
        assert stage.started_at is None
        assert stage.pull_events() == []


def test_stage_rejects_repeated_observations_and_changes_after_end() -> None:
    discovery = make_event(StageInstanceDiscoveredDomainEvent)
    stage = StageInstanceAggregate(id=discovery.aggregate_id)
    start = replace(make_event(StageInstanceStartedDomainEvent), aggregate_id=stage.id)
    update = replace(
        make_event(StageTopicChangedDomainEvent),
        aggregate_id=stage.id,
        topic=StageInstanceTopicNameValue("Новая тема"),
    )
    end = replace(make_event(StageInstanceEndedDomainEvent), aggregate_id=stage.id)
    for event in (discovery, start, update, end):
        stage.observe(event)
        stage.observe(event)
    stage.observe(replace(update, topic=StageInstanceTopicNameValue("Поздняя тема")))
    assert stage.topic == update.topic
    assert stage.pull_events() == [discovery, start, update, end]

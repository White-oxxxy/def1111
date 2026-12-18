from dataclasses import replace
from datetime import timedelta

from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDeletedDomainEvent,
    MessageDiscoveredInHistoryDomainEvent,
    MessageEditedDomainEvent,
)
from src.domain.values.message.base import MessageContentValue, MessageTextValue
from tests.factories.events import make_event


def test_late_import_updates_only_the_older_part_and_replays_identically() -> None:
    created = make_event(MessageCreatedDomainEvent)
    created.edited_at = None
    message = MessageAggregate(id=created.aggregate_id)
    message.observe(created)
    edit = make_event(MessageEditedDomainEvent)
    edit.aggregate_id = message.id
    edit.occurred_at = created.sent_at + timedelta(seconds=2)
    edit.content = MessageContentValue(text=MessageTextValue(""))
    message.observe(edit)
    imported = replace(
        make_event(MessageDiscoveredInHistoryDomainEvent),
        aggregate_id=message.id,
        sent_at=created.sent_at,
        edited_at=created.sent_at + timedelta(seconds=1),
        content=MessageContentValue(text=MessageTextValue("old"), media=()),
    )
    message.observe(imported)
    message.observe(replace(imported))
    events = message.pull_events()
    assert len(events) == 3
    for result in (message, MessageAggregate.rehydrate(events)):
        assert result.content == MessageContentValue(
            text=MessageTextValue(""), media=()
        )
        assert result.text_updated_at == edit.occurred_at
        assert result.media_updated_at == imported.edited_at


def test_late_edit_cannot_restore_deleted_content() -> None:
    deleted = make_event(MessageDeletedDomainEvent)
    message = MessageAggregate(id=deleted.aggregate_id)
    message.observe(deleted)
    edit = make_event(MessageEditedDomainEvent)
    edit.aggregate_id = message.id
    message.observe(edit)
    assert message.content is None
    assert message.text_updated_at is message.media_updated_at is None

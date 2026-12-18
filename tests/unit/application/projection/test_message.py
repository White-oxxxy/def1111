from datetime import timedelta

import pytest

from src.application.ports.media_storage.reference import MediaReference
from src.application.ports.readers.message_feed.exception import (
    InvalidMessageProjectionException,
)
from src.application.projection.message.convertor import MessageReadModelConvertor
from src.application.projection.message.gallery import MessageGalleryConvertor
from src.application.projection.message.policy import MessageVisibilityPolicy
from src.application.projection.message.validator import MessageProjectionValidator
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDeletedDomainEvent,
)
from src.domain.values.message.base import MessageContentValue, MessageTextValue
from tests.factories.events import make_event


@pytest.mark.parametrize("media", [None, ()])
def test_unknown_and_empty_media(media: tuple[()] | None) -> None:
    event = make_event(MessageCreatedDomainEvent)
    event.content = MessageContentValue(text=MessageTextValue(""), media=media)
    aggregate = MessageAggregate(id=event.aggregate_id)
    aggregate.observe(event)

    saved = MessageReadModelConvertor.from_aggregate(
        event,
        aggregate,
        content=MessageVisibilityPolicy.content(aggregate),
        edited_at=event.edited_at,
    )
    assert saved.media == media
    assert saved.text == ""
    assert saved.aggregate_version == 1
    assert aggregate.loaded_version.value == 0
    assert aggregate.pull_events() == [event]


def test_media_ownership_and_deleted_message() -> None:
    event = make_event(MessageCreatedDomainEvent)
    aggregate = MessageAggregate(id=event.aggregate_id)
    aggregate.observe(event)
    saved = MessageReadModelConvertor.from_aggregate(
        event,
        aggregate,
        content=MessageVisibilityPolicy.content(aggregate),
        edited_at=event.edited_at,
    )
    gallery = MessageGalleryConvertor.from_message(saved)
    assert gallery.media
    reference = MediaReference(
        guild_id="11", message_id="44", source="attachment", media_id="321"
    )
    assert gallery.media[0].file_id == reference.file_id
    assert (
        MediaReference(
            guild_id="12", message_id="44", source="attachment", media_id="321"
        ).file_id
        != reference.file_id
    )

    deleted = make_event(MessageDeletedDomainEvent)
    deleted.aggregate_id = event.aggregate_id
    deleted.occurred_at = event.observed_at + timedelta(seconds=1)
    aggregate.observe(deleted)
    saved = MessageReadModelConvertor.from_aggregate(
        deleted,
        aggregate,
        content=MessageVisibilityPolicy.content(aggregate),
        edited_at=event.edited_at,
    )
    assert saved.deleted and saved.text is None and saved.media is None
    assert MessageGalleryConvertor.from_message(saved).media is None


def test_mismatched_message_cannot_supply_projection_ids() -> None:
    created = make_event(MessageCreatedDomainEvent)
    aggregate = MessageAggregate(id=created.aggregate_id)
    aggregate.observe(created)
    other = make_event(MessageDeletedDomainEvent)
    other.aggregate_id = MessageAggregate.new_stream_id()
    with pytest.raises(InvalidMessageProjectionException):
        MessageProjectionValidator.validate(aggregate, other)

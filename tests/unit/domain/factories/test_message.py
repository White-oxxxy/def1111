from datetime import UTC, datetime, timedelta

import pytest

from src.domain.aggregates.message.base import MessageAggregate
from src.domain.event.message import (
    MessageCreatedDomainEvent,
    MessageDiscoveredInHistoryDomainEvent,
    MessageOriginRecordedDomainEvent,
)
from src.domain.factories.message import MessageEventFactory
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.webhook import WebhookDiscordIdValue


@pytest.mark.parametrize(
    ("history", "event_type"),
    [(False, MessageCreatedDomainEvent), (True, MessageDiscoveredInHistoryDomainEvent)],
)
def test_origin_preserves_metadata(
    history: bool, event_type: type[MessageOriginRecordedDomainEvent]
) -> None:
    sent = datetime(2026, 1, 1, tzinfo=UTC)
    observed = sent + timedelta(days=1)
    event = MessageEventFactory.origin(
        aggregate_id=MessageAggregate.new_stream_id(),
        guild_id="11",
        channel_id="22",
        message_id="33",
        author_id="44",
        author_is_bot=False,
        message_type=0,
        sent_at=sent,
        observed_at=observed,
        occurred_at=sent,
        from_history=history,
    )
    assert type(event) is event_type
    assert event.author_discord_id == UserDiscordIdValue("44")
    assert event.webhook_discord_id is None
    assert event.author_is_bot is False and event.message_type == 0
    assert event.sent_at == event.occurred_at == sent
    assert event.observed_at == observed


def test_webhook_origin_has_no_synthetic_author() -> None:
    sent = datetime(2026, 1, 1, tzinfo=UTC)
    event = MessageEventFactory.origin(
        aggregate_id=MessageAggregate.new_stream_id(),
        guild_id="11",
        channel_id="22",
        message_id="33",
        webhook_id="55",
        sent_at=sent,
        observed_at=sent,
        from_history=False,
    )
    assert event.webhook_discord_id == WebhookDiscordIdValue("55")
    assert event.author_discord_id is event.author_is_bot is None

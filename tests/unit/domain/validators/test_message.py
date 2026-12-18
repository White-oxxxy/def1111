from dataclasses import replace

import pytest

from src.domain.aggregates.activity.exception import (
    ActivitysEventsBelongToDifferentStreamsException,
)
from src.domain.aggregates.message.base import MessageAggregate
from src.domain.aggregates.message.exception import (
    DifferentMessagesChannelIdException,
    DifferentMessagesEventsException,
    DifferentMessagesGuildIdException,
)
from src.domain.event.message import MessageCreatedDomainEvent
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue
from tests.factories.events import make_event


def test_wrong_stream_is_rejected_before_duplicate_filter_and_on_replay() -> None:
    first = make_event(MessageCreatedDomainEvent)
    message = MessageAggregate(id=first.aggregate_id)
    message.observe(first)
    other = replace(
        first,
        channel_discord_id=ChannelDiscordIdValue("999"),
        aggregate_version=first.aggregate_version.bump(),
    )
    with pytest.raises(DifferentMessagesChannelIdException):
        message.observe(other)
    with pytest.raises(DifferentMessagesChannelIdException):
        MessageAggregate.rehydrate([first, other])
    with pytest.raises(ActivitysEventsBelongToDifferentStreamsException):
        message.observe(replace(first, aggregate_id=MessageAggregate.new_stream_id()))
    with pytest.raises(DifferentMessagesGuildIdException):
        message.observe(replace(first, guild_discord_id=GuildDiscordIdValue("999")))
    with pytest.raises(DifferentMessagesEventsException):
        message.observe(replace(first, message_discord_id=MessageDiscordIdValue("999")))
    assert message.pull_events() == [first]

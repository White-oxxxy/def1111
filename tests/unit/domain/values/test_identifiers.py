from typing import Any
from uuid import uuid4

import pytest

from src.domain.values.aggregate import AggregateVersion
from src.domain.values.channel import ChannelDiscordIdValue
from src.domain.values.discord_id import DiscordIdValue
from src.domain.values.entity import EntityIdValue
from src.domain.values.exception import (
    EmptyValueException,
    InvalidNumberTypeException,
    InvalidValueTypeException,
    NotPositiveNumberException,
    NumberIsntIntegerException,
)
from src.domain.values.guild import GuildDiscordIdValue
from src.domain.values.message.base import MessageDiscordIdValue
from src.domain.values.message.media import MediaDiscordIdValue
from src.domain.values.stage.base import StageInstanceDiscordIdValue
from src.domain.values.stage.exception import (
    StageInstanceDiscordIdIncorrectFormatException,
)
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.webhook import WebhookDiscordIdValue


@pytest.mark.parametrize(
    "kind",
    [
        GuildDiscordIdValue,
        ChannelDiscordIdValue,
        MessageDiscordIdValue,
        UserDiscordIdValue,
        WebhookDiscordIdValue,
        MediaDiscordIdValue,
    ],
)
def test_identifiers_are_non_blank_strings(kind: type[DiscordIdValue]) -> None:
    assert kind(_value="18446744073709551615").value == "18446744073709551615"
    for value in ("", "   "):
        with pytest.raises(EmptyValueException):
            kind(_value=value)
    number: Any = 42
    with pytest.raises(InvalidValueTypeException):
        kind(_value=number)


def test_identifier_types_have_distinct_identity() -> None:
    values = {
        UserDiscordIdValue("1"),
        ChannelDiscordIdValue("1"),
        GuildDiscordIdValue("1"),
    }
    assert len(values) == 3
    assert UserDiscordIdValue("1") in values
    assert UserDiscordIdValue("1") != "1"


@pytest.mark.parametrize("value", ["", "0", "01", "abc", "１２", " 1"])
def test_stage_id_requires_a_positive_decimal(value: str) -> None:
    with pytest.raises(StageInstanceDiscordIdIncorrectFormatException):
        StageInstanceDiscordIdValue(value)


def test_entity_id_requires_uuid() -> None:
    identifier = uuid4()
    assert EntityIdValue(identifier).value == identifier
    text: Any = str(identifier)
    with pytest.raises(InvalidValueTypeException):
        EntityIdValue(text)


def test_version_is_a_non_negative_integer() -> None:
    initial = AggregateVersion.initial()
    assert initial.value == 0
    assert initial < initial.bump() == AggregateVersion(1)
    assert len({initial, AggregateVersion(0)}) == 1
    for value in (True, False):
        with pytest.raises(NumberIsntIntegerException):
            AggregateVersion(value)
    with pytest.raises(NotPositiveNumberException):
        AggregateVersion(-1)
    text: Any = "1"
    with pytest.raises(InvalidNumberTypeException):
        AggregateVersion(text)

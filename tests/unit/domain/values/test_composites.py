from dataclasses import replace
from typing import Any

import pytest

from src.domain.values.base import (
    BaseValueObject,
    CompositeValueObject,
    SimpleValueObject,
)
from src.domain.values.exception import InvalidValueTypeException
from src.domain.values.message.base import MessageContentValue, MessageTextValue
from src.domain.values.message.exception import (
    EmptyMessageContentException,
    UnsupportedCollectionTypeForMediaException,
)
from src.domain.values.message.media import (
    MediaDiscordIdValue,
    MessageMediaKind,
    MessageMediaSource,
    MessageMediaValue,
)
from src.domain.values.reaction.base import (
    EmojiKeyValue,
    EmojiKind,
    ReactionKeyValue,
    ReactionType,
)
from src.domain.values.reaction.exception import (
    InvalidReactionKeyException,
    UnexpectedEmojiTypeException,
)
from src.domain.values.user import UserDiscordIdValue
from src.domain.values.voice.base import VoiceFlagsValue
from src.domain.values.voice.exception import InvalidVoiceFlagsException


@pytest.mark.parametrize(
    "value_type",
    [
        MessageContentValue,
        MessageMediaValue,
        EmojiKeyValue,
        ReactionKeyValue,
        VoiceFlagsValue,
    ],
)
def test_composite_value_contract(value_type: type[BaseValueObject]) -> None:
    assert issubclass(value_type, CompositeValueObject)
    assert not issubclass(value_type, SimpleValueObject)


def test_simple_and_composite_values_share_the_base_contract() -> None:
    text = MessageTextValue("Привет")
    content = MessageContentValue(text=text)
    assert isinstance(text, BaseValueObject)
    assert isinstance(content, BaseValueObject)
    assert isinstance(text, SimpleValueObject)
    assert not isinstance(text, CompositeValueObject)
    assert content == MessageContentValue(text=MessageTextValue("Привет"))
    assert len({content, replace(content)}) == 1


def test_unknown_content_and_explicit_clear_are_distinct() -> None:
    with pytest.raises(EmptyMessageContentException):
        MessageContentValue()
    assert MessageContentValue(text=MessageTextValue("")).media is None
    assert MessageContentValue(media=()).text is None


def test_only_typed_immutable_media_are_valid() -> None:
    media = MessageMediaValue(
        media_discord_id=MediaDiscordIdValue(_value="77"),
        kind=MessageMediaKind.GIF,
        source=MessageMediaSource.ATTACHMENT,
    )
    content = MessageContentValue(media=(media,))
    assert content.media == (media,)
    mutable: Any = [media]
    wrong: Any = MessageTextValue("77")
    with pytest.raises(UnsupportedCollectionTypeForMediaException):
        MessageContentValue(media=mutable)
    with pytest.raises(InvalidValueTypeException):
        MessageContentValue(media=(wrong,))
    with pytest.raises(InvalidValueTypeException):
        replace(media, media_discord_id=wrong)


@pytest.mark.parametrize(
    "field", ["muted", "deafened", "self_muted", "self_deafened", "suppressed"]
)
@pytest.mark.parametrize("value", ["false", 0, 1, None])
def test_voice_flags_are_boolean(field: str, value: Any) -> None:
    with pytest.raises(InvalidVoiceFlagsException):
        VoiceFlagsValue(**{field: value})


def test_reaction_key_validates_its_components() -> None:
    emoji = EmojiKeyValue(EmojiKind.UNICODE, "👩🏽‍💻")
    key = ReactionKeyValue(UserDiscordIdValue("1"), emoji, ReactionType.NORMAL)
    assert len({key, replace(key, reaction_type=ReactionType.BURST)}) == 2
    raw: Any = "normal"
    with pytest.raises(InvalidReactionKeyException):
        replace(key, reaction_type=raw)
    with pytest.raises(InvalidReactionKeyException):
        replace(key, user_discord_id=raw)
    with pytest.raises(UnexpectedEmojiTypeException):
        EmojiKeyValue(EmojiKind.CUSTOM, "01")


@pytest.mark.parametrize("field", ["url", "content_type", "filename"])
def test_media_metadata_types_cannot_be_swapped(field: str) -> None:
    media = MessageMediaValue(
        media_discord_id=MediaDiscordIdValue(_value="77"),
        kind=MessageMediaKind.IMAGE,
        source=MessageMediaSource.ATTACHMENT,
    )
    wrong: Any = MessageTextValue("value")
    with pytest.raises(InvalidValueTypeException):
        replace(media, **{field: wrong})

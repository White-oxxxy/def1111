from dataclasses import dataclass

from src.domain.validators.discord_id import DiscordIdValidator
from src.domain.validators.values import non_blank
from src.domain.values.base import SimpleValueObject
from src.domain.values.discord_id import DiscordIdValue
from src.domain.values.stage.exception import (
    StageInstanceDiscordIdIncorrectFormatException,
    StageInstanceTopicCannotBeBlankStringException,
)


@dataclass(
    frozen=True,
    slots=True,
)
class StageInstanceDiscordIdValue(DiscordIdValue):
    def __post_init__(self) -> None:
        if not DiscordIdValidator.is_positive_decimal(self.value):
            raise StageInstanceDiscordIdIncorrectFormatException()


@dataclass(
    frozen=True,
    slots=True,
)
class StageInstanceTopicNameValue(SimpleValueObject[str]):
    def __post_init__(self) -> None:
        if not non_blank(self.value):
            raise StageInstanceTopicCannotBeBlankStringException()

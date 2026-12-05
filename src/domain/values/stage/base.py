from dataclasses import dataclass

from src.domain.values.base import SimpleValueObject
from src.domain.values.stage.exception import (
    StageInstanceDiscordIdIncorrectFormatException,
    StageInstanceTopicCannotBeBlankStringException,
)


@dataclass(
    frozen=True, 
    slots=True,
)
class StageInstanceDiscordIdValue(SimpleValueObject[str]):
    _value: str

    def validate(self) -> None:
        super().validate()

        if (
            not isinstance(self._value, str)
            or not self._value.isascii()
            or not self._value.isdecimal()
            or self._value.startswith("0")
        ):
            raise StageInstanceDiscordIdIncorrectFormatException()


@dataclass(
    frozen=True, 
    slots=True,
)
class StageInstanceTopicNameValue(SimpleValueObject[str]):
    _value: str

    def validate(self) -> None:
        super().validate()
        
        if (
            not isinstance(self._value, str) 
            or not self._value.strip()
        ):
                raise StageInstanceTopicCannotBeBlankStringException()
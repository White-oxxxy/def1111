from dataclasses import dataclass
from functools import total_ordering
from typing import Self, override

from src.domain.values.base import SimpleValueObject
from src.domain.values.exception import NumberIsntIntegerException
from src.domain.values.validators import is_positive


@total_ordering
@dataclass(
    frozen=True,
    slots=True,
)
class AggregateVersion(SimpleValueObject[int]):
    _value: int

    @override
    def validate(self) -> None:
        is_positive(value=self.value)

        if not isinstance(self._value, int):
            raise NumberIsntIntegerException(current_number=self._value)

    def bump(self) -> Self:
        return type(self)(self.value + 1)

    @classmethod
    def initial(cls) -> Self:
        return cls(0)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, AggregateVersion):
            return NotImplemented

        return self.value == other.value

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, AggregateVersion):
            return NotImplemented

        return self.value < other.value

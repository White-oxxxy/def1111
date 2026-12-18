from abc import (
    ABC,
    abstractmethod,
)
from dataclasses import dataclass

from src.domain.exception import DomainException
from src.domain.types import Number


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class ValueObjectException(
    DomainException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Value object exception"

        return message


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class EmptyValueException(ValueObjectException):
    @property
    def message(self) -> str:
        message = "Value cannot be empty!"

        return message


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class ValueTooLongException(ValueObjectException):
    _max_len: int
    current_len: int

    @property
    def message(self) -> str:
        message = (
            f"Value too long! Current len {self.current_len}, max len {self._max_len}"
        )

        return message


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class ValueTooShortException(ValueObjectException):
    _min_len: int
    current_len: int

    @property
    def message(self) -> str:
        message = (
            f"Value too short! Current len {self.current_len}, min len {self._min_len}"
        )

        return message


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class InvalidNumberTypeException(ValueObjectException):
    @property
    def message(self) -> str:
        message = "Value must be a number (int, float, Decimal)!"

        return message


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class NumberIsntIntegerException(ValueObjectException):
    current_number: Number

    @property
    def message(self) -> str:
        message = f"Number must be integer! Current number type is {type(self.current_number)}"

        return message


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class NotPositiveNumberException(ValueObjectException):
    value: Number

    @property
    def message(self) -> str:
        message = f"Value must be positive! Got {self.value}"

        return message


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class UnsupportedCompositeValueTypeException(ValueObjectException):
    @property
    def message(self) -> str:
        message = "Cannot create composite value object without fields!"

        return message


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class UnsupportedSimpleValueTypeException(ValueObjectException):
    class_name: str

    @property
    def message(self) -> str:
        message = (
            f"{self.class_name} must declare '_value' with a concrete runtime type"
        )

        return message

from src.domain.types import Number
from src.domain.values.exception import (
    InvalidNumberTypeException,
    NotPositiveNumberException,
    NumberIsntIntegerException,
)


def validate_version(value: object) -> None:
    if not isinstance(value, Number):
        raise InvalidNumberTypeException()
    if type(value) is not int:
        raise NumberIsntIntegerException(current_number=value)
    if value < 0:
        raise NotPositiveNumberException(value=value)


def non_blank(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())

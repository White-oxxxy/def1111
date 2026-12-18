from collections.abc import Sized

from src.domain.types import Number
from src.domain.values.exception import (
    InvalidNumberTypeException,
    NotPositiveNumberException,
    ValueTooLongException,
    ValueTooShortException,
)


def is_positive(value: object) -> None:
    if not isinstance(value, Number):
        raise InvalidNumberTypeException()

    if value < 0:
        raise NotPositiveNumberException(value=value)


def len_validate(
    value: Sized,
    max_len: int,
    min_len: int,
) -> None:
    value_len: int = len(value)

    if value_len > max_len:
        raise ValueTooLongException(
            _max_len=max_len,
            current_len=value_len,
        )

    if value_len < min_len:
        raise ValueTooShortException(
            _min_len=min_len,
            current_len=value_len,
        )


def non_blank(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())

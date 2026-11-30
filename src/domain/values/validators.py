from src.domain.types import Number
from src.domain.values.base import ValueType
from src.domain.values.exception import (
    InvalidNumberTypeException,
    NotPositiveNumberException,
    ValueTooLongException,
    ValueTooShortException,
)


def is_positive(value: ValueType) -> None: #pyright: ignore[reportInvalidTypeVarUse]
    if not(isinstance(value, Number)):
        raise InvalidNumberTypeException()

    if value < 0:
        raise NotPositiveNumberException(value=value)


def len_validate(
    value: ValueType, #pyright: ignore[reportInvalidTypeVarUse]
    max_len: int,
    min_len:int,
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
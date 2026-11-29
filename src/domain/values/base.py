from abc import (
    ABC,
    abstractmethod,
)
from dataclasses import dataclass
from typing import (
    Any,
    TypeVar,
)

from src.domain.values.exception import EmptyValueException


@dataclass(
    frozen=True,
    slots=True,
)
class BaseValueObject(ABC):
    def __post_init__(self) -> None:
        cls = type(self)

        annotations = getattr(cls, "__annotations__", {})
        value_type = annotations.get("_value")

        if value_type is None:
            raise TypeError(
                f"{cls.__name__} must declare '_value' with a concrete runtime type"
            )

        self.validate()

    @abstractmethod
    def validate(self) -> None:
        raise NotImplementedError()


ValueType = TypeVar("ValueType", bound=Any)


@dataclass(
    frozen=True,
    slots=True,
)
class SimpleValueObject[ValueType](BaseValueObject):
    _value: ValueType

    def validate(self) -> None:
            if self._value is None:
                raise EmptyValueException()
    
    @property
    def value(self) -> ValueType:
        return self._value
    
    @property
    def as_generic(self) -> ValueType:
        return self._value
    
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SimpleValueObject):
            raise NotImplementedError
    
        return self._value == other._value


@dataclass(
    frozen=True,
    slots=True,
)
class CompositeValueObject(BaseValueObject): ...
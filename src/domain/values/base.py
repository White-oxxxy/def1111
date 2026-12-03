from abc import (
    ABC,
    abstractmethod,
)
from dataclasses import dataclass
from typing import (
    Any,
    TypeVar,
)

from src.domain.values.exception import (
    EmptyValueException,
    UnsupportedCompositeValueTypeException,
    UnsupportedSimpleValueTypeException,
)


@dataclass(
    frozen=True,
    slots=True,
)
class BaseValueObject(ABC):
    def __post_init__(self) -> None:
        cls = type(self)

        if cls.__name__ != "CompositeValueObject":
            annotations = getattr(cls, "__annotations__", {})
            value_type = annotations.get("_value")

            if value_type is None:
                raise UnsupportedSimpleValueTypeException(class_name=cls.__name__)
        else:
            annotations = getattr(cls, "__annotations__", {})
            if not annotations:
                raise UnsupportedCompositeValueTypeException()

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
class CompositeValueObject(BaseValueObject):
    def __post_init__(self) -> None:
        self.validate()
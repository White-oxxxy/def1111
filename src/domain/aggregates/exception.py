from abc import (
    ABC,
    abstractmethod,
)
from dataclasses import dataclass

from src.domain.exception import DomainException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class AggregateException(
    DomainException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Aggregate exception"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class AggregateAlreadyExistException(DomainException):
    @property
    def message(self) -> str:
        message = "Aggregate already exist!"

        return message
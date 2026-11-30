from abc import (
    ABC,
    abstractmethod,
)
from dataclasses import dataclass

from src.domain.exception import DomainException


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class EventStoreException(
    DomainException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Event store exception!"

        return message


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
)
class OptimisticLockException(EventStoreException):
    @property
    def message(self) -> str:
        message = "Aggregate version mismatch: concurrent modification detected"

        return message
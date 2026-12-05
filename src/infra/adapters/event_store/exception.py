from abc import (
    ABC,
    abstractmethod,
)
from dataclasses import dataclass

from src.infra.adapters.exception import InfraAdaptersException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class EventStoreImplException(
    InfraAdaptersException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Event store impl exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class EventNotRegisteredException(EventStoreImplException):
    event_name: str
    version: int

    @property
    def message(self) -> str:
        message = f"Событие '{self.event_name}' с версией {self.version} не зарегистрировано."
        
        return message
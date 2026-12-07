from abc import (
    ABC,
    abstractmethod,
)
from dataclasses import dataclass

from uuid_utils import UUID

from src.infra.adapters.exception import InfraAdaptersException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InboxException(
    InfraAdaptersException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Inbox exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InboxMessageAlreadyExistException(InboxException):
    event_id: UUID

    @property
    def message(self) -> str:
        message = f"Message with event id {self.event_id} already exist!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class InboxMessageNotFoundException(InboxException):
    event_id: str

    @property
    def message(self) -> str:
        message = f"Message with event id {self.event_id} not found!"

        return message
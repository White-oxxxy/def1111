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
class MessageBrokerException(
    InfraAdaptersException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Message broker exception!"

        return message


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class IncorrectMessageBodyException(MessageBrokerException):
    @property
    def message(self) -> str:
        message = "Kafka message body must contain encoded bytes"

        return message
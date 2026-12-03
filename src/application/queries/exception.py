from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.application.exception import ApplicationException


@dataclass(
    frozen=True,
    slots=True,
    eq=False
)
class QueryHandlerException(
    ApplicationException,
    ABC,
):
    @property
    @abstractmethod
    def message(self) -> str:
        message = "Query handler exception!"

        return message
from abc import (
    ABC,
    abstractmethod,
)
from dataclasses import dataclass
from typing import override

from src.infra.adapters.exception import InfraAdaptersException


@dataclass(
    frozen=True,
    slots=True,
    eq=False,
)
class ConvertorException(
    InfraAdaptersException,
    ABC,
):
    @property
    @abstractmethod
    @override
    def message(self) -> str:
        return "Convertor exception!"

    @override
    def __str__(self) -> str:
        return self.message

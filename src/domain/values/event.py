from dataclasses import dataclass

from src.domain.values.base import SimpleValueObject


@dataclass(
    frozen=True,
    slots=True,
)
class DomainEventType(SimpleValueObject[str]):
    _value: str

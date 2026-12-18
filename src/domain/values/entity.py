from dataclasses import dataclass
from uuid import UUID

from src.domain.values.base import SimpleValueObject


@dataclass(
    frozen=True,
    slots=True,
)
class EntityIdValue(SimpleValueObject[UUID]):
    _value: UUID

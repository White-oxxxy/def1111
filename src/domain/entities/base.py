from abc import ABC
from dataclasses import (
    dataclass,
    field,
)
from datetime import (
    UTC,
    datetime,
)
from uuid import UUID

from src.domain.values.base import SimpleValueObject


@dataclass(
    frozen=True,
    slots=True,
)
class EntityIdValue(SimpleValueObject[UUID]):
    _value: UUID


@dataclass(
    kw_only=True,
    slots=True,
    init=False,
    eq=False,
)
class Entity[TId: EntityIdValue](ABC):
    id: TId = field(repr=False)

    @property
    def get_id(self) -> TId:
        return self.id

    def __hash__(self) -> int:
        return hash(self.id.value)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Entity):
            return NotImplemented

        return self.id == other.id


@dataclass(
    kw_only=True,
    slots=True,
    init=False,
    eq=False,
)
class TimestampEntity(
    Entity[EntityIdValue],
    ABC,
):
    created_at: datetime = field(
        default_factory=lambda: datetime.now(UTC),
        init=False
    )
    updated_at: datetime | None = field(default=None, init=False)

    @property
    def get_created_time(self) -> datetime:
        return self.created_at

    @property
    def get_updated_time(self) -> datetime | None:
        return self.updated_at

    def _touch(self) -> None:
        self.updated_at = datetime.now(tz=UTC)
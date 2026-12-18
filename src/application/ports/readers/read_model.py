from abc import ABC
from dataclasses import dataclass

from src.application.ports.readers.query import PageCursor


@dataclass
class BaseReadModel(ABC): ...


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class Page[T]:
    items: tuple[T, ...]
    next_cursor: PageCursor | None

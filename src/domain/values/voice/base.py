from dataclasses import dataclass

from src.domain.values.base import CompositeValueObject
from src.domain.values.voice.exception import InvalidVoiceFlagsException


@dataclass(
    frozen=True,
    slots=True,
)
class VoiceFlagsValue(CompositeValueObject):
    muted: bool = False
    deafened: bool = False
    self_muted: bool = False
    self_deafened: bool = False
    suppressed: bool = False

    def __post_init__(self) -> None:
        flags = (
            self.muted,
            self.deafened,
            self.self_muted,
            self.self_deafened,
            self.suppressed,
        )
        if not all(isinstance(value, bool) for value in flags):
            raise InvalidVoiceFlagsException()

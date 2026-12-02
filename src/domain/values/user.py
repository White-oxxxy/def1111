from dataclasses import dataclass

from src.domain.values.base import SimpleValueObject


@dataclass(
    frozen=True,
    slots=True,
)
class UserDiscordIdValue(SimpleValueObject[str]):
    _value: str

    def validate(self) -> None:
        return super().validate()
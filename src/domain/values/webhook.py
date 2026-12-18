from dataclasses import dataclass
from typing import override

from src.domain.values.base import SimpleValueObject


@dataclass(
    frozen=True,
    slots=True,
)
class WebhookDiscordIdValue(SimpleValueObject[str]):
    _value: str

    @override
    def validate(self) -> None:
        return super().validate()

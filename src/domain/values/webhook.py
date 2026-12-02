from dataclasses import dataclass

from src.domain.values.base import SimpleValueObject


@dataclass(
    frozen=True,
    slots=True,
)
class WebhookDiscordIdValue(SimpleValueObject[str]):
    _value: str

    def validate(self) -> None:
        return super().validate()
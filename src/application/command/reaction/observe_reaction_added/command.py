from dataclasses import dataclass
from typing import Literal

from src.application.command.observation import ObservationCommand, valid_id
from src.application.command.reaction.observe_reaction_added.exception import (
    InvalidObservationException,
)
from src.application.command.reaction.validation import valid_reaction
from src.domain.values.reaction.base import ReactionKeyValue


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObserveReactionAddedCommand(ObservationCommand):
    channel_id: str
    message_id: str
    reaction: ReactionKeyValue
    message_author_id: str | None = None
    source: Literal["gateway"] = "gateway"

    def __post_init__(self) -> None:
        self._validate_observation(
            InvalidObservationException, self.channel_id, self.message_id
        )

        if (
            self.source != "gateway"
            or not valid_reaction(self.reaction)
            or (
                self.message_author_id is not None
                and not valid_id(self.message_author_id)
            )
        ):
            raise InvalidObservationException()

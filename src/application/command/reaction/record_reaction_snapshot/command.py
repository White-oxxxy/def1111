from dataclasses import dataclass
from typing import Literal

from src.application.command.observation import ObservationCommand
from src.application.command.reaction.record_reaction_snapshot.exception import (
    InvalidObservationException,
)
from src.application.command.reaction.validation import valid_reaction
from src.domain.values.reaction.base import ReactionKeyValue


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class RecordReactionSnapshotCommand(ObservationCommand):
    channel_id: str
    message_id: str
    reactions: frozenset[ReactionKeyValue]
    source: Literal["reconciliation"] = "reconciliation"

    def __post_init__(self) -> None:
        self._validate_observation(
            InvalidObservationException, self.channel_id, self.message_id
        )

        if (
            self.source != "reconciliation"
            or not isinstance(self.reactions, frozenset)
            or not all(valid_reaction(item) for item in self.reactions)
        ):
            raise InvalidObservationException()

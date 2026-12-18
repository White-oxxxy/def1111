from dataclasses import dataclass
from typing import override

from src.application.ports.readers.reaction.projection_writer import (
    ReactionProjectionWriter,
)
from src.application.projection.base import ProjectionHandler
from src.application.projection.reaction.convertor import ReactionEventConvertor
from src.application.projection.reaction.exception import ReactionProjectionException
from src.domain.aggregates.reaction.base import MessageReactionAggregate
from src.domain.event.base import DomainEvent
from src.domain.event.reaction import ReactionDomainEvent


@dataclass(
    slots=True,
    kw_only=True,
)
class ReactionProjectionHandler(ProjectionHandler):
    event_type = ReactionDomainEvent
    _reactions: ReactionProjectionWriter
    _reaction_convertor: ReactionEventConvertor

    @override
    async def _write(self, events: list[DomainEvent], *, last_version: int) -> None:
        latest = events[-1]
        if not isinstance(latest, ReactionDomainEvent):
            raise ReactionProjectionException()

        reactions = MessageReactionAggregate.rehydrate(events)
        await self._reactions.save_active(
            self._reaction_convertor.from_aggregate(latest, reactions),
            version=latest.aggregate_version.value,
        )

        for event in events:
            if (
                isinstance(event, ReactionDomainEvent)
                and event.aggregate_version.value > last_version
            ):
                await self._reactions.save_history(
                    self._reaction_convertor.from_event(event),
                    version=event.aggregate_version.value,
                )

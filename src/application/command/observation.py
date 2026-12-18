import logging
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from src.application.command.base import BaseCommand, BaseCommandHandler
from src.application.command.exception import CommandHandlerException
from src.application.handler_log import HandlerLogContext
from src.application.ports.event_bus import EventBus
from src.domain.aggregates.activity.base import ActivityAggregate
from src.domain.event.base import DomainEvent
from src.domain.event_store.base import EventStore, StreamKey
from src.domain.validators.values import non_blank


def valid_id(value: object) -> bool:
    return non_blank(value)


def aware(value: object) -> bool:
    return isinstance(value, datetime) and value.utcoffset() is not None


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ObservationCommand(BaseCommand):
    observation_id: UUID
    guild_id: str
    observed_at: datetime
    occurred_at: datetime | None = None

    def _validate_observation(
        self,
        error: type[CommandHandlerException],
        *identifiers: str,
    ) -> None:
        if (
            not isinstance(self.observation_id, UUID)
            or not valid_id(self.guild_id)
            or not all(valid_id(value) for value in identifiers)
            or not aware(self.observed_at)
            or (self.occurred_at is not None and not aware(self.occurred_at))
        ):
            raise error()


@dataclass(
    slots=True,
    kw_only=True,
)
class ObservationHandler[T: ObservationCommand](BaseCommandHandler[T]):
    _event_store: EventStore
    _event_bus: EventBus

    def _log_context(
        self,
        logger: logging.Logger,
        command: T,
        **identifiers: str | None,
    ) -> HandlerLogContext:
        return HandlerLogContext(
            logger=logger,
            handler_name=type(self).__name__,
            operation="command.handle",
            observation_id=command.observation_id,
            guild_discord_id=command.guild_id,
            **identifiers,
        )

    async def _load[A: ActivityAggregate](
        self,
        key: StreamKey,
        aggregate_type: type[A],
    ) -> A:
        aggregate_id = await self._event_store.get_or_create_stream(key)
        history = await self._event_store.load(aggregate_id)

        return (
            aggregate_type.rehydrate(history)
            if history
            else aggregate_type(id=aggregate_id)
        )

    async def _save_and_publish(
        self,
        observation_id: UUID,
        *aggregates: ActivityAggregate,
    ) -> bool:
        pending: list[DomainEvent] = []

        for aggregate in aggregates:
            events = aggregate.pull_events()
            if not events:
                continue

            if (
                aggregate.loaded_version.value
                and await self._event_store.has_observation(
                    aggregate_id=aggregate.id,
                    observation_id=observation_id,
                )
            ):
                continue

            await self._event_store.save(
                events,
                expected_version=aggregate.loaded_version,
                observation_id=observation_id,
            )
            pending.extend(events)

        for event in pending:
            await self._event_bus.publish(event=event)

        return bool(pending)

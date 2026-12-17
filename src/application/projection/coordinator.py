import logging
from dataclasses import dataclass
from uuid import UUID

from src.application.handler_log import HandlerLogContext
from src.application.ports.projection_offsets import ProjectionKey, ProjectionOffsets
from src.application.projection.base import ProjectionHandler
from src.application.projection.exception import (
    IncompleteStreamException,
    InvalidProjectionNotificationException,
)
from src.domain.event_store.base import AggregateType, EventStore, StreamKey
from src.domain.event_store.exception import (
    CorruptedStreamException,
    StreamNotFoundException,
)
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.entity import EntityIdValue

logger = logging.getLogger(__name__)


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ProjectionNotification:
    event_id: UUID
    event_type: str
    aggregate_id: EntityIdValue
    version: AggregateVersion
    stream_key: StreamKey


@dataclass(
    slots=True,
    kw_only=True,
)
class ProjectionCoordinator:
    _event_store: EventStore
    _offsets: ProjectionOffsets
    _handlers: dict[AggregateType, ProjectionHandler]

    async def handle(self, notification: ProjectionNotification) -> None:
        key = notification.stream_key
        handler = self._handlers.get(key.aggregate_type)
        if handler is None:
            raise InvalidProjectionNotificationException()

        position = ProjectionKey(
            projection="analytics",
            generation=1,
            aggregate_id=notification.aggregate_id.value,
        )
        log_context = HandlerLogContext(
            logger=logger,
            handler_name=type(handler).__name__,
            operation="projection.handle",
            event_id=notification.event_id,
            aggregate_id=position.aggregate_id,
            aggregate_type=key.aggregate_type.value,
            guild_discord_id=key.guild_id,
        )

        with log_context:
            try:
                stream = await self._event_store.find_stream(key)
                if stream != notification.aggregate_id:
                    if stream is None:
                        await self._event_store.get_current_agg_version(
                            notification.aggregate_id
                        )

                    raise InvalidProjectionNotificationException()

                version = notification.version.value
                offset = await self._offsets.get_for_update(position)
                if offset is not None and offset >= version:
                    log_context.unchanged = True

                    return

                events = await self._event_store.load(
                    notification.aggregate_id,
                    through_version=notification.version,
                )

            except (StreamNotFoundException, CorruptedStreamException) as err:
                raise IncompleteStreamException() from err

            if not events or events[-1].aggregate_version != notification.version:
                raise IncompleteStreamException()

            latest = events[-1]
            if (
                latest.id != notification.event_id
                or latest.type.value != notification.event_type
            ):
                raise InvalidProjectionNotificationException()

            await handler.handle(
                events,
                last_version=offset if offset is not None else -1,
            )
            await self._offsets.advance(position, version)

import logging
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.events import event_log_context
from src.infra.adapters.message_broker.integration_events.activity import (
    ActivityIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.db.convertors.domain_event import DomainEventModelConvertor
from src.infra.db.convertors.event_store import AggregateStreamModelConvertor
from src.infra.db.models.event_store import AggregateStreamModel, DomainEventModel
from src.infra.db.models.projection import ProjectionOffsetModel
from src.infra.projections.analytics import AnalyticsProjectionWriter
from src.infra.projections.exception import IncompleteStreamException

logger = logging.getLogger(__name__)


@dataclass
class AnalyticsProjectionHandler:
    _session: AsyncSession
    _convertor: DomainEventModelConvertor
    _writer: AnalyticsProjectionWriter

    async def __call__(self, event: BaseIntegrationEvent) -> None:
        if (
            not isinstance(event, ActivityIntegrationEvent)
            or event.source_context != "Analytics"
            or event.aggregate_version is None
            or event.aggregate_version < 0
        ):
            raise InboxMessageRejectedException(event_id=event.event_id)

        try:
            aggregate_id = UUID(event.aggregate_id)

        except ValueError as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

        version = event.aggregate_version
        extra = {
            "event_id": event.event_id,
            "aggregate_id": event.aggregate_id,
            "aggregate_version": version,
            "log_type": LogType.DEV,
        }
        with event_log_context(
            event,
            operation="projection.handle",
            guild_discord_id=event.guild_discord_id,
        ):
            stream = await self._session.get(AggregateStreamModel, aggregate_id)

            if stream is None or stream.current_version < version:
                raise IncompleteStreamException()

            guild_id, _ = AggregateStreamModelConvertor.from_orm(stream).stream_key

            if (
                stream.aggregate_type != event.aggregate_type
                or guild_id != event.guild_discord_id
            ):
                raise InboxMessageRejectedException(event_id=event.event_id)

            offset = await self._session.get(
                ProjectionOffsetModel,
                ("analytics", 1, aggregate_id),
                with_for_update=True,
            )
            last_version = offset.last_version if offset is not None else -1

            if last_version >= version:
                logger.debug(
                    msg="Analytics projection: stream already processed",
                    extra=extra,
                )

                return

            rows = (
                await self._session.scalars(
                    select(DomainEventModel)
                    .where(
                        DomainEventModel.aggregate_id == aggregate_id,
                        DomainEventModel.aggregate_version <= version,
                    )
                    .order_by(DomainEventModel.aggregate_version)
                )
            ).all()

            if not rows or rows[-1].aggregate_version != version:
                raise IncompleteStreamException()

            if (
                rows[-1].event_id != event.event_id
                or rows[-1].event_type != event.event_type
            ):
                raise InboxMessageRejectedException(event_id=event.event_id)

            events = [self._convertor.from_orm(row) for row in rows]
            await self._writer.save(events, last_version=last_version)

            if offset is None:
                self._session.add(
                    ProjectionOffsetModel(
                        projection="analytics",
                        generation=1,
                        aggregate_id=aggregate_id,
                        last_version=version,
                    )
                )
            else:
                offset.last_version = version

            await self._session.flush()

            logger.debug(
                msg="Analytics projection: stream indexed",
                extra=extra,
            )

from dataclasses import dataclass
from uuid import UUID

from src.application.projection.coordinator import (
    ProjectionCoordinator,
    ProjectionNotification,
)
from src.application.projection.exception import InvalidProjectionNotificationException
from src.domain.event_store.base import AggregateType, StreamKey
from src.domain.event_store.exception import InvalidStreamKeyException
from src.domain.values.aggregate import AggregateVersion
from src.domain.values.entity import EntityIdValue
from src.infra.adapters.inbox_outbox.exception.inbox import (
    InboxMessageRejectedException,
)
from src.infra.adapters.log.events import event_log_context
from src.infra.adapters.message_broker.integration_events.base import (
    BaseIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.message import (
    MessageIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.reaction import (
    ReactionIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.stage import (
    StageInstanceIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.voice import (
    VoiceIntegrationEvent,
)


@dataclass
class AnalyticsProjectionHandler:
    _coordinator: ProjectionCoordinator

    @staticmethod
    def _notification(event: BaseIntegrationEvent) -> ProjectionNotification:
        match event:
            case MessageIntegrationEvent():
                aggregate_type = AggregateType.MESSAGE
                entity_id = event.message_discord_id
            case ReactionIntegrationEvent():
                aggregate_type = AggregateType.REACTIONS
                entity_id = event.message_discord_id
            case VoiceIntegrationEvent():
                aggregate_type = AggregateType.VOICE
                entity_id = event.user_discord_id
            case StageInstanceIntegrationEvent():
                aggregate_type = AggregateType.STAGE
                entity_id = event.stage_instance_discord_id
            case _:
                raise InboxMessageRejectedException(event_id=event.event_id)

        if (
            event.source_context != "Analytics"
            or event.aggregate_type != aggregate_type.value
            or not isinstance(event.aggregate_id, str)
            or type(event.aggregate_version) is not int
            or event.aggregate_version < 1
        ):
            raise InboxMessageRejectedException(event_id=event.event_id)

        try:
            return ProjectionNotification(
                event_id=event.event_id,
                event_type=event.event_type,
                aggregate_id=EntityIdValue(UUID(event.aggregate_id)),
                version=AggregateVersion(event.aggregate_version),
                stream_key=StreamKey(
                    aggregate_type=aggregate_type,
                    guild_id=event.guild_discord_id,
                    entity_id=entity_id,
                ),
            )

        except (ValueError, InvalidStreamKeyException) as err:
            raise InboxMessageRejectedException(event_id=event.event_id) from err

    async def __call__(self, event: BaseIntegrationEvent) -> None:
        with event_log_context(event, operation="projection.handle"):
            notification = self._notification(event)
            try:
                await self._coordinator.handle(notification)

            except InvalidProjectionNotificationException as err:
                raise InboxMessageRejectedException(event_id=event.event_id) from err

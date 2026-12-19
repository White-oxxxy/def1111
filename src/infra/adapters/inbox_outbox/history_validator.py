from src.infra.adapters.inbox_outbox.exception.integration import (
    IntegrationEventConversionException,
)
from src.infra.adapters.message_broker.integration_events.guild_history import (
    GuildHistoryIntegrationEvent,
)
from src.infra.adapters.message_broker.integration_events.history_coverage import (
    HistoryCoverageIntegrationEvent,
)


class HistoryEventValidator:
    @staticmethod
    def validate_fact(event: GuildHistoryIntegrationEvent) -> None:
        if (
            event.revision < 1
            or event.aggregate_version < 1
            or event.stream_position < 1
            or (event.retracted and event.revision == 1)
            or (
                event.last_confirmed_at is not None
                and event.first_conflicting_at is not None
                and event.last_confirmed_at > event.first_conflicting_at
            )
        ):
            raise IntegrationEventConversionException(event_id=event.event_id)

    @staticmethod
    def validate_coverage(event: HistoryCoverageIntegrationEvent) -> None:
        if (
            event.aggregate_version < 1
            or event.stream_position < 0
            or event.checked_through_at < event.tracking_started_at
        ):
            raise IntegrationEventConversionException(event_id=event.event_id)

        gap = event.gap
        if gap is None:
            return

        if gap.resumed_at is not None and gap.resumed_at < gap.opened_at:
            raise IntegrationEventConversionException(event_id=event.event_id)

        if gap.status == "restored":
            if gap.remaining or gap.resumed_at is None:
                raise IntegrationEventConversionException(event_id=event.event_id)
            return

        if not gap.remaining:
            raise IntegrationEventConversionException(event_id=event.event_id)

        previous_end = gap.opened_at
        for interval in gap.remaining:
            if (
                previous_end is None
                or interval.start_at < previous_end
                or (
                    interval.end_at is not None and interval.end_at <= interval.start_at
                )
                or (
                    gap.resumed_at is not None
                    and (interval.end_at is None or interval.end_at > gap.resumed_at)
                )
            ):
                raise IntegrationEventConversionException(event_id=event.event_id)
            previous_end = interval.end_at

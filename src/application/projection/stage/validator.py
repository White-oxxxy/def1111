from src.application.projection.stage.exception import StageProjectionException
from src.domain.aggregates.stage.base import StageInstanceAggregate
from src.domain.event.base import DomainEvent
from src.domain.event.stage import StageInstanceDomainEvent


class StageProjectionValidator:
    @staticmethod
    def validate(
        aggregate: StageInstanceAggregate, event: DomainEvent
    ) -> StageInstanceDomainEvent:
        if (
            not isinstance(event, StageInstanceDomainEvent)
            or aggregate.id != event.aggregate_id
            or aggregate.guild_discord_id != event.guild_discord_id
            or aggregate.stage_instance_discord_id != event.stage_instance_discord_id
            or aggregate.channel_discord_id != event.channel_discord_id
        ):
            raise StageProjectionException()

        return event

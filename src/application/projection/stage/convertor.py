from src.application.ports.readers.stage_instance.read_model import StageInstance
from src.application.projection.stage.exception import StageProjectionException
from src.domain.aggregates.stage.base import StageInstanceAggregate


class StageInstanceConvertor:
    @staticmethod
    def from_aggregate(aggregate: StageInstanceAggregate) -> StageInstance:
        if (
            not aggregate.guild_discord_id
            or not aggregate.stage_instance_discord_id
            or not aggregate.channel_discord_id
        ):
            raise StageProjectionException()

        return StageInstance(
            guild_id=aggregate.guild_discord_id.value,
            stage_instance_id=aggregate.stage_instance_discord_id.value,
            aggregate_id=aggregate.id.value,
            channel_id=aggregate.channel_discord_id.value,
            topic=aggregate.topic.value if aggregate.topic else None,
            discovered_at=aggregate.discovered_at,
            started_at=aggregate.started_at,
            ended_at=aggregate.ended_at,
        )

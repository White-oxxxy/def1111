from operator import attrgetter

from adaptix import P
from adaptix.conversion import from_param, impl_converter, link

from src.application.ports.readers.stage_instance.read_model import StageInstance
from src.domain.aggregates.stage.base import StageInstanceAggregate
from src.domain.event.stage import StageInstanceDomainEvent


def _topic(stage: StageInstanceAggregate) -> str | None:
    return stage.topic.value if stage.topic else None


class StageInstanceConvertor:
    @staticmethod
    @impl_converter(
        recipe=[
            link(P.guild_discord_id, P.guild_id, coercer=attrgetter("value")),
            link(
                P.stage_instance_discord_id,
                P.stage_instance_id,
                coercer=attrgetter("value"),
            ),
            link(P.aggregate_id, P.aggregate_id, coercer=attrgetter("value")),
            link(P.channel_discord_id, P.channel_id, coercer=attrgetter("value")),
            link(from_param("stage"), P.topic, coercer=_topic),
            link(
                from_param("stage"),
                P.discovered_at,
                coercer=attrgetter("discovered_at"),
            ),
            link(from_param("stage"), P.started_at, coercer=attrgetter("started_at")),
            link(from_param("stage"), P.ended_at, coercer=attrgetter("ended_at")),
        ]
    )
    def from_aggregate(
        event: StageInstanceDomainEvent, stage: StageInstanceAggregate
    ) -> StageInstance: ...

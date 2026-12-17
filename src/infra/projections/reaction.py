from typing import override

from src.application.ports.readers.reaction.exception import ReactionException
from src.application.ports.readers.reaction.projection_writer import (
    ReactionProjectionWriter,
)
from src.application.ports.readers.reaction.read_model import (
    MessageReactions,
    ReactionEvent,
)
from src.infra.projections.base import ElasticsearchProjectionWriter
from src.infra.projections.indices import AnalyticsIndex


class ElasticsearchReactionProjectionWriter(
    ElasticsearchProjectionWriter, ReactionProjectionWriter
):
    indices = (
        AnalyticsIndex.REACTION_HISTORY,
        AnalyticsIndex.ACTIVE_REACTIONS,
    )
    error = ReactionException

    @override
    async def save_history(self, item: ReactionEvent, *, version: int) -> None:
        await self._save(
            AnalyticsIndex.REACTION_HISTORY,
            str(item.event_id),
            item,
            version,
        )

    @override
    async def save_active(self, item: MessageReactions, *, version: int) -> None:
        await self._save(
            AnalyticsIndex.ACTIVE_REACTIONS,
            f"{item.guild_id}:{item.message_id}",
            item,
            version,
        )

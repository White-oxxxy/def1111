from typing import override

from src.application.ports.readers.reaction.exception import ReactionException
from src.application.ports.readers.reaction.query import (
    ActiveReactionsQuery,
    ReactionHistoryQuery,
)
from src.application.ports.readers.reaction.read_model import (
    MessageReactions,
    ReactionEvent,
)
from src.application.ports.readers.reaction.reader import ReactionReader
from src.application.ports.readers.read_model import Page
from src.infra.projections.indices import AnalyticsIndex
from src.infra.readers.base import ElasticsearchPageReader, reading
from src.infra.readers.filters import period, scope_filters, terms


class ElasticsearchReactionReader(ElasticsearchPageReader, ReactionReader):
    @override
    async def read_history(self, query: ReactionHistoryQuery) -> Page[ReactionEvent]:
        return await self._page(
            query,
            AnalyticsIndex.REACTION_HISTORY,
            ReactionEvent,
            filters=[
                period("effective_at", query),
                *terms(
                    message_id=query.message_id,
                    actor_id=query.actor_id,
                    action=query.action,
                    reaction_type=query.reaction_type,
                ),
            ],
            timestamp="effective_at",
            identity="event_id",
            error=ReactionException,
        )

    @override
    async def read_active(self, query: ActiveReactionsQuery) -> MessageReactions | None:
        with reading("active-reactions", query, ReactionException):
            response = await self._adapter.search(
                self._indices[AnalyticsIndex.ACTIVE_REACTIONS],
                query={
                    "bool": {
                        "filter": [
                            *scope_filters(query),
                            *terms(message_id=query.message_id),
                        ]
                    }
                },
                size=1,
            )
            hits = response["hits"]["hits"]

            if not hits:
                return None

            return self._convertor.from_document(hits[0]["_source"], MessageReactions)

from typing import override

from src.application.ports.readers.activity_timeline.exception import (
    ActivityTimelineException,
)
from src.application.ports.readers.activity_timeline.query import ActivityTimelineQuery
from src.application.ports.readers.activity_timeline.read_model import ActivityEvent
from src.application.ports.readers.activity_timeline.reader import (
    ActivityTimelineReader,
)
from src.application.ports.readers.read_model import Page
from src.infra.projections.indices import AnalyticsIndex
from src.infra.readers.base import ElasticsearchPageReader
from src.infra.readers.filters import period, terms


class ElasticsearchActivityTimelineReader(
    ElasticsearchPageReader, ActivityTimelineReader
):
    @override
    async def read(self, query: ActivityTimelineQuery) -> Page[ActivityEvent]:
        filters = [
            period("effective_at", query),
            *terms(event_type=query.event_type, message_id=query.message_id),
        ]
        participants = terms(
            **{
                "participants.user_id": query.user_id,
                "participants.role": query.role,
            }
        )

        if participants:
            filters.append(
                {
                    "nested": {
                        "path": "participants",
                        "query": {"bool": {"filter": participants}},
                    }
                }
            )

        return await self._page(
            query,
            AnalyticsIndex.ACTIVITY,
            ActivityEvent,
            filters=filters,
            timestamp="effective_at",
            identity="event_id",
            error=ActivityTimelineException,
        )

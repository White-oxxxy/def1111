from typing import override

from src.application.ports.readers.activity_timeline.exception import (
    ActivityTimelineException,
)
from src.application.ports.readers.activity_timeline.projection_writer import (
    ActivityTimelineProjectionWriter,
)
from src.application.ports.readers.activity_timeline.read_model import ActivityEvent
from src.infra.projections.base import ElasticsearchProjectionWriter
from src.infra.projections.indices import AnalyticsIndex


class ElasticsearchActivityTimelineProjectionWriter(
    ElasticsearchProjectionWriter, ActivityTimelineProjectionWriter
):
    indices = (AnalyticsIndex.ACTIVITY,)
    error = ActivityTimelineException

    @override
    async def save(self, item: ActivityEvent, *, version: int) -> None:
        await self._save(
            AnalyticsIndex.ACTIVITY,
            str(item.event_id),
            item,
            version,
        )

from typing import override

from src.application.ports.readers.stage_instance.exception import (
    StageInstanceException,
)
from src.application.ports.readers.stage_instance.projection_writer import (
    StageInstanceProjectionWriter,
)
from src.application.ports.readers.stage_instance.read_model import StageInstance
from src.infra.projections.base import ElasticsearchProjectionWriter
from src.infra.projections.indices import AnalyticsIndex


class ElasticsearchStageInstanceProjectionWriter(
    ElasticsearchProjectionWriter, StageInstanceProjectionWriter
):
    indices = (AnalyticsIndex.STAGE,)
    error = StageInstanceException

    @override
    async def save(self, item: StageInstance, *, version: int) -> None:
        await self._save(
            AnalyticsIndex.STAGE,
            str(item.aggregate_id),
            item,
            version,
        )

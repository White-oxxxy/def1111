from typing import override

from src.application.ports.readers.read_model import Page
from src.application.ports.readers.stage_instance.exception import (
    StageInstanceException,
)
from src.application.ports.readers.stage_instance.query import StageInstanceQuery
from src.application.ports.readers.stage_instance.read_model import StageInstance
from src.application.ports.readers.stage_instance.reader import StageInstanceReader
from src.infra.projections.indices import AnalyticsIndex
from src.infra.readers.base import ElasticsearchPageReader
from src.infra.readers.filters import any_of, missing, overlap, period, terms


class ElasticsearchStageInstanceReader(ElasticsearchPageReader, StageInstanceReader):
    @override
    async def read(self, query: StageInstanceQuery) -> Page[StageInstance]:
        known = overlap(
            query.start, query.end, start_field="started_at", end_field="ended_at"
        )
        observed = overlap(
            query.start, query.end, start_field="discovered_at", end_field="ended_at"
        )
        only_end = {
            "bool": {
                "filter": [
                    missing("discovered_at"),
                    period("ended_at", query),
                ],
            },
        }
        without_start = {
            "bool": {
                "filter": [
                    missing("started_at"),
                    any_of(observed, only_end),
                ]
            }
        }

        return await self._page(
            query,
            AnalyticsIndex.STAGE,
            StageInstance,
            filters=[
                any_of(known, without_start),
                *terms(stage_instance_id=query.stage_instance_id),
            ],
            timestamp="started_at",
            identity="aggregate_id",
            error=StageInstanceException,
        )

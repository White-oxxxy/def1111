import logging
from dataclasses import dataclass
from typing import override

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.projection_offsets import ProjectionKey, ProjectionOffsets
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.db.models.projection import ProjectionOffsetModel

logger = logging.getLogger(__name__)


@dataclass
class SQLAlchemyProjectionOffsets(ProjectionOffsets):
    _session: AsyncSession

    @override
    async def get_for_update(self, key: ProjectionKey) -> int | None:
        with LogContext(
            operation="projection_offsets.get_for_update",
            aggregate_id=key.aggregate_id,
        ):
            statement = (
                select(ProjectionOffsetModel.last_version)
                .where(
                    ProjectionOffsetModel.projection == key.projection,
                    ProjectionOffsetModel.generation == key.generation,
                    ProjectionOffsetModel.aggregate_id == key.aggregate_id,
                )
                .with_for_update()
            )

            return await self._session.scalar(statement)

    @override
    async def advance(self, key: ProjectionKey, version: int) -> None:
        with LogContext(
            operation="projection_offsets.advance",
            aggregate_id=key.aggregate_id,
        ):
            statement = insert(ProjectionOffsetModel).values(
                projection=key.projection,
                generation=key.generation,
                aggregate_id=key.aggregate_id,
                last_version=version,
            )
            await self._session.execute(
                statement.on_conflict_do_update(
                    index_elements=[
                        ProjectionOffsetModel.projection,
                        ProjectionOffsetModel.generation,
                        ProjectionOffsetModel.aggregate_id,
                    ],
                    set_={
                        "last_version": version,
                        "updated_at": func.now(),
                    },
                    where=ProjectionOffsetModel.last_version < version,
                )
            )
            logger.debug(
                msg="Projection offsets: saved stream position",
                extra={
                    "aggregate_id": key.aggregate_id,
                    "aggregate_version": version,
                    "log_type": LogType.DEV,
                },
            )

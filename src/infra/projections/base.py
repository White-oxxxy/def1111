import logging
from dataclasses import dataclass
from typing import ClassVar

from src.application.ports.readers.exception import (
    AnalyticsException,
    InvalidAnalyticsDocumentException,
)
from src.infra.adapters.elasticsearch.adapter import (
    ElasticsearchAdapter,
    ElasticsearchDocument,
)
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchException,
    ElasticsearchVersionConflictException,
)
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.convertors.analytics import AnalyticsDocumentConvertor
from src.infra.projections.indices import (
    AnalyticsIndex,
    AnalyticsIndices,
    index_mapping,
)

logger = logging.getLogger(__name__)


@dataclass
class ElasticsearchProjectionWriter:
    _adapter: ElasticsearchAdapter
    _indices: AnalyticsIndices
    _convertor: AnalyticsDocumentConvertor

    indices: ClassVar[tuple[AnalyticsIndex, ...]]
    error: ClassVar[type[AnalyticsException]]

    async def ensure_indices(self) -> None:
        for index in self.indices:
            target = self._indices[index]

            with LogContext(operation="projection.ensure_index", index=target.name):
                try:
                    await self._adapter.create_index(
                        target, mappings=index_mapping(index)
                    )

                except ElasticsearchException as err:
                    logger.error(
                        msg="Analytics projection: failed to prepare index",
                        extra={
                            "index": target.name,
                            "error_type": type(err).__name__,
                            "log_type": LogType.DEV,
                        },
                    )

                    raise self.error() from err

                logger.debug(
                    msg="Analytics projection: index ready",
                    extra={
                        "index": target.name,
                        "log_type": LogType.DEV,
                    },
                )

    async def _save(
        self,
        index: AnalyticsIndex,
        document_id: str,
        source: object,
        version: int,
    ) -> None:
        target = self._indices[index]
        fields = {
            "index": target.name,
            "document_id": document_id,
            "aggregate_version": version,
        }
        extra = {
            **fields,
            "log_type": LogType.DEV,
        }

        with LogContext(operation="projection.save", **fields):
            try:
                if version < 0:
                    raise InvalidAnalyticsDocumentException()

                document = ElasticsearchDocument(
                    id=document_id,
                    source=self._convertor.to_document(source),
                    version=version + 1,
                )

                await self._adapter.index(target, document)

            except ElasticsearchVersionConflictException:
                logger.debug(
                    msg="Analytics projection: skipped duplicate or older version",
                    extra=extra,
                )

                return

            except (ElasticsearchException, InvalidAnalyticsDocumentException) as err:
                logger.error(
                    msg="Analytics projection: failed to save document",
                    extra={
                        **extra,
                        "error_type": type(err).__name__,
                    },
                )

                raise self.error() from err

            logger.debug(
                msg="Analytics projection: document saved",
                extra=extra,
            )

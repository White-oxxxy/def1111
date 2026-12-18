import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import TracebackType
from typing import Any, override

from elasticsearch import (
    ApiError,
    AsyncElasticsearch,
    BadRequestError,
    ConflictError,
    NotFoundError,
    TransportError,
)

from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchBulkException,
    ElasticsearchException,
    ElasticsearchVersionConflictException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchIndex
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext

logger = logging.getLogger(__name__)


class _ElasticsearchOperation(LogContext):
    def __init__(
        self,
        operation: str,
        index: str,
        **context: str,
    ) -> None:
        super().__init__(operation=operation, index=index, **context)
        self._extra = {
            "log_type": LogType.DEV,
            "operation": operation,
            "index": index,
            **context,
        }

    @override
    def __exit__(
        self,
        error_type: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            self._log_result(error)

        finally:
            super().__exit__(error_type, error, traceback)

    def _log_result(self, error: BaseException | None) -> None:
        if error is None:
            logger.debug(
                msg="Elasticsearch: operation completed",
                extra=self._extra,
            )

            return

        if isinstance(error, ElasticsearchVersionConflictException):
            logger.debug(
                msg="Elasticsearch: document version conflict",
                extra=self._extra,
            )

            return

        logger.error(
            msg="Elasticsearch: operation failed",
            extra={
                **self._extra,
                "error_type": type(error).__name__,
            },
        )

        if isinstance(error, (ApiError, TransportError)):
            raise ElasticsearchException() from error


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class ElasticsearchDocument:
    id: str
    source: Mapping[str, object] = field(repr=False)
    version: int | None = None


@dataclass(slots=True)
class ElasticsearchSnapshot:
    id: str = field(repr=False)
    indices: tuple[str, ...]


@dataclass
class ElasticsearchAdapter:
    _client: AsyncElasticsearch

    async def create_index(
        self,
        index: ElasticsearchIndex,
        mappings: Mapping[str, object],
        *,
        extend_mapping: bool = False,
    ) -> None:
        with _ElasticsearchOperation("create_index", index.name):
            if not await self._client.indices.exists(index=index.name):
                try:
                    await self._client.indices.create(
                        index=index.name,
                        mappings=mappings,
                    )
                    return
                except BadRequestError as err:
                    if err.error != "resource_already_exists_exception":
                        raise

            properties = mappings.get("properties")
            if extend_mapping and isinstance(properties, dict):
                current = await self._client.indices.get_mapping(index=index.name)
                fields = current[index.name]["mappings"].get("properties", {})
                missing = {
                    key: value for key, value in properties.items() if key not in fields
                }
                if missing:
                    await self._client.indices.put_mapping(
                        index=index.name, properties=missing
                    )

    async def index(
        self,
        index: ElasticsearchIndex,
        document: ElasticsearchDocument,
    ) -> None:
        with _ElasticsearchOperation(
            "index",
            index.name,
            document_id=document.id,
        ):
            try:
                await self._client.index(
                    index=index.name,
                    id=document.id,
                    document=document.source,
                    version=document.version,
                    version_type="external" if document.version is not None else None,
                )

            except ConflictError as err:
                if err.error == "version_conflict_engine_exception":
                    raise ElasticsearchVersionConflictException() from err

                raise

    async def bulk(
        self,
        index: ElasticsearchIndex,
        documents: Sequence[ElasticsearchDocument],
    ) -> None:
        if not documents:
            return

        operations: list[Mapping[str, object]] = []

        for document in documents:
            metadata: dict[str, object] = {"_id": document.id}

            if document.version is not None:
                metadata.update(
                    version=document.version,
                    version_type="external",
                )

            operations.extend(({"index": metadata}, document.source))

        with _ElasticsearchOperation("bulk", index.name):
            result = await self._client.bulk(
                index=index.name,
                operations=operations,
            )

            if result["errors"]:
                raise ElasticsearchBulkException(
                    failed_ids=tuple(
                        item["index"]["_id"]
                        for item in result["items"]
                        if "error" in item["index"]
                    )
                )

    async def get(
        self,
        index: ElasticsearchIndex,
        document_id: str,
    ) -> dict[str, Any] | None:
        with _ElasticsearchOperation(
            "get",
            index.name,
            document_id=document_id,
        ):
            try:
                result = await self._client.get(
                    index=index.name,
                    id=document_id,
                )

            except NotFoundError as err:
                if isinstance(err.body, dict) and err.body.get("found") is False:
                    return None

                raise
            return result["_source"]

    async def delete(
        self,
        index: ElasticsearchIndex,
        document_id: str,
    ) -> bool:
        with _ElasticsearchOperation(
            "delete",
            index.name,
            document_id=document_id,
        ):
            try:
                await self._client.delete(
                    index=index.name,
                    id=document_id,
                )

            except NotFoundError as err:
                if isinstance(err.body, dict) and err.body.get("result") == "not_found":
                    return False

                raise
            return True

    async def open_snapshot(
        self,
        indices: Sequence[ElasticsearchIndex],
    ) -> ElasticsearchSnapshot:
        names = tuple(index.name for index in indices)

        if not names:
            raise ElasticsearchException()

        with _ElasticsearchOperation("open_snapshot", ",".join(names)):
            result = await self._client.open_point_in_time(
                index=names,
                keep_alive="1m",
                allow_partial_search_results=False,
            )

            return ElasticsearchSnapshot(
                id=result["id"],
                indices=names,
            )

    async def close_snapshot(self, snapshot: ElasticsearchSnapshot) -> None:
        with _ElasticsearchOperation("close_snapshot", ",".join(snapshot.indices)):
            await self._client.close_point_in_time(id=snapshot.id)

    async def search(
        self,
        index: ElasticsearchIndex,
        *,
        query: Mapping[str, Any],
        size: int = 10,
        sort: Sequence[Mapping[str, Any]] | None = None,
        search_after: Sequence[int | str] | None = None,
        aggregations: Mapping[str, Any] | None = None,
        snapshot: ElasticsearchSnapshot | None = None,
    ) -> dict[str, Any]:
        with _ElasticsearchOperation("search", index.name):
            pit = None

            if snapshot is not None:
                if index.name not in snapshot.indices:
                    raise ElasticsearchException()

                pit = {"id": snapshot.id, "keep_alive": "1m"}
                query = {
                    "bool": {
                        "filter": [
                            {"term": {"_index": index.name}},
                            query,
                        ],
                    },
                }

            response = await self._client.search(
                index=index.name if snapshot is None else None,
                pit=pit,
                allow_partial_search_results=False,
                track_total_hits=False,
                query=query,
                sort=sort,
                search_after=search_after,
                size=size,
                aggregations=aggregations,
            )

            body = response.body

            if snapshot is not None:
                snapshot.id = body.get("pit_id", snapshot.id)

            if body["timed_out"] or body.get("_shards", {}).get("failed"):
                raise ElasticsearchException()

            return body

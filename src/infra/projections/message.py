import logging
from dataclasses import dataclass
from typing import override

from src.application.ports.readers.message_feed.exception import MessageFeedException
from src.application.ports.readers.message_feed.projection_writer import (
    MessageProjectionWriter,
)
from src.application.ports.readers.message_feed.read_model import MessageReadModel
from src.infra.adapters.elasticsearch.adapter import (
    ElasticsearchAdapter,
    ElasticsearchDocument,
)
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchException,
    ElasticsearchVersionConflictException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchIndex
from src.infra.adapters.log.constants import LogType
from src.infra.adapters.log.context import LogContext
from src.infra.convertors.message import MessageDocumentConvertor

logger = logging.getLogger(__name__)


class MessageIndex(ElasticsearchIndex): ...


@dataclass
class ElasticsearchMessageProjectionWriter(MessageProjectionWriter):
    _adapter: ElasticsearchAdapter
    _index: MessageIndex
    _convertor: MessageDocumentConvertor

    async def ensure_index(self) -> None:
        with LogContext(operation="projection.ensure_index", index=self._index.name):
            try:
                await self._adapter.create_index(
                    self._index,
                    extend_mapping=True,
                    mappings={
                        "dynamic": "strict",
                        "properties": {
                            "guild_discord_id": {"type": "keyword"},
                            "channel_discord_id": {"type": "keyword"},
                            "message_discord_id": {"type": "keyword"},
                            "author_discord_id": {"type": "keyword"},
                            "webhook_discord_id": {"type": "keyword"},
                            "aggregate_version": {"type": "long"},
                            "message_type": {"type": "long"},
                            "author_is_bot": {"type": "boolean"},
                            "sent_at": {"type": "date_nanos"},
                            "edited_at": {"type": "date_nanos"},
                            "deleted": {"type": "boolean"},
                            "text": {"type": "text", "index": False},
                            "media": {"type": "object", "enabled": False},
                        },
                    },
                )

            except ElasticsearchException as err:
                logger.error(
                    msg="Message projection: failed to prepare index",
                    extra={
                        "index": self._index.name,
                        "error_type": type(err).__name__,
                        "log_type": LogType.DEV,
                    },
                )

                raise MessageFeedException() from err

            logger.debug(
                msg="Message projection: index ready",
                extra={
                    "index": self._index.name,
                    "log_type": LogType.DEV,
                },
            )

    @override
    async def save(self, message: MessageReadModel) -> None:
        fields = {
            "index": self._index.name,
            "guild_discord_id": message.guild_discord_id,
            "channel_discord_id": message.channel_discord_id,
            "message_discord_id": message.message_discord_id,
            "aggregate_version": message.aggregate_version,
        }
        extra = {
            **fields,
            "log_type": LogType.DEV,
        }

        with LogContext(operation="projection.save", **fields):
            try:
                document = ElasticsearchDocument(
                    id=f"{message.guild_discord_id}:{message.message_discord_id}",
                    source=self._convertor.to_document(message),
                    version=message.aggregate_version + 1,
                )

                await self._adapter.index(self._index, document)

            except ElasticsearchVersionConflictException:
                logger.debug(
                    msg="Message projection: skipped duplicate or older version",
                    extra=extra,
                )

                return

            except (ElasticsearchException, MessageFeedException) as err:
                logger.error(
                    msg="Message projection: failed to save document",
                    extra={
                        **extra,
                        "error_type": type(err).__name__,
                    },
                )

                if isinstance(err, MessageFeedException):
                    raise

                raise MessageFeedException() from err

            logger.debug(
                msg="Message projection: document saved",
                extra=extra,
            )

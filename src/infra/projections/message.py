from dataclasses import dataclass
from typing import override

from src.application.ports.message_feed.exception import MessageFeedException
from src.application.ports.message_feed.projection_writer import MessageProjectionWriter
from src.application.ports.message_feed.read_model import MessageReadModel
from src.infra.adapters.elasticsearch.adapter import (
    ElasticsearchAdapter,
    ElasticsearchDocument,
)
from src.infra.adapters.elasticsearch.exception import (
    ElasticsearchException,
    ElasticsearchVersionConflictException,
)
from src.infra.adapters.elasticsearch.settings import ElasticsearchIndex
from src.infra.convertors.message import MessageDocumentConvertor


class MessageIndex(ElasticsearchIndex): ...


@dataclass
class ElasticsearchMessageProjectionWriter(MessageProjectionWriter):
    _adapter: ElasticsearchAdapter
    _index: MessageIndex
    _convertor: MessageDocumentConvertor

    async def ensure_index(self) -> None:
        try:
            await self._adapter.create_index(
                self._index,
                mappings={
                    "dynamic": "strict",
                    "properties": {
                        "guild_discord_id": {"type": "keyword"},
                        "channel_discord_id": {"type": "keyword"},
                        "message_discord_id": {"type": "keyword"},
                        "author_discord_id": {"type": "keyword"},
                        "webhook_discord_id": {"type": "keyword"},
                        "aggregate_version": {"type": "long"},
                        "sent_at": {"type": "date_nanos"},
                        "edited_at": {"type": "date_nanos"},
                        "deleted": {"type": "boolean"},
                        "text": {"type": "text", "index": False},
                        "media": {"type": "object", "enabled": False},
                    },
                },
            )

        except ElasticsearchException as err:
            raise MessageFeedException() from err

    @override
    async def save(self, message: MessageReadModel) -> None:
        document = ElasticsearchDocument(
            id=f"{message.guild_discord_id}:{message.message_discord_id}",
            source=self._convertor.to_document(message),
            version=message.aggregate_version + 1,
        )

        try:
            await self._adapter.index(self._index, document)

        except ElasticsearchVersionConflictException:
            return

        except ElasticsearchException as err:
            raise MessageFeedException() from err

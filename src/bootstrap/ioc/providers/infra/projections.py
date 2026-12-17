import os

from dishka import Provider, Scope, provide

from src.application.ports.readers.message_feed.projection_writer import MessageProjectionWriter
from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.convertors.message import MessageDocumentConvertor
from src.infra.projections.message import (
    ElasticsearchMessageProjectionWriter,
    MessageIndex,
)


class ProjectionsProvider(Provider):
    @provide(scope=Scope.APP)
    def message_index(self) -> MessageIndex:
        return MessageIndex(
            os.getenv("ELASTICSEARCH_MESSAGE_INDEX", "analytics-messages-v1")
        )

    @provide(scope=Scope.APP)
    async def message_writer(
        self,
        adapter: ElasticsearchAdapter,
        index: MessageIndex,
        convertor: MessageDocumentConvertor,
    ) -> MessageProjectionWriter:
        writer = ElasticsearchMessageProjectionWriter(
            adapter,
            index,
            convertor,
        )

        await writer.ensure_index()

        return writer

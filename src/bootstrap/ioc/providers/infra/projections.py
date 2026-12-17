import os

from dishka import Provider, Scope, provide

from src.application.ports.projection_offsets import ProjectionOffsets
from src.application.ports.readers.activity_timeline.projection_writer import (
    ActivityTimelineProjectionWriter,
)
from src.application.ports.readers.media_gallery.projection_writer import (
    MediaGalleryProjectionWriter,
)
from src.application.ports.readers.message_feed.projection_writer import (
    MessageProjectionWriter,
)
from src.application.ports.readers.reaction.projection_writer import (
    ReactionProjectionWriter,
)
from src.application.ports.readers.stage_instance.projection_writer import (
    StageInstanceProjectionWriter,
)
from src.application.ports.readers.voice_activity.projection_writer import (
    VoiceActivityProjectionWriter,
)
from src.infra.adapters.elasticsearch.adapter import ElasticsearchAdapter
from src.infra.adapters.projection_offsets.adapter import SQLAlchemyProjectionOffsets
from src.infra.convertors.analytics import AnalyticsDocumentConvertor
from src.infra.convertors.message import MessageDocumentConvertor
from src.infra.projections.activity import ElasticsearchActivityTimelineProjectionWriter
from src.infra.projections.analytics import AnalyticsProjectionWriter
from src.infra.projections.handler import AnalyticsProjectionHandler
from src.infra.projections.indices import AnalyticsIndices
from src.infra.projections.media import ElasticsearchMediaGalleryProjectionWriter
from src.infra.projections.message import (
    ElasticsearchMessageProjectionWriter,
    MessageIndex,
)
from src.infra.projections.reaction import ElasticsearchReactionProjectionWriter
from src.infra.projections.stage import ElasticsearchStageInstanceProjectionWriter
from src.infra.projections.voice import ElasticsearchVoiceActivityProjectionWriter


class ProjectionsProvider(Provider):
    analytics_handler = provide(AnalyticsProjectionHandler, scope=Scope.REQUEST)
    offsets = provide(
        SQLAlchemyProjectionOffsets,
        provides=ProjectionOffsets,
        scope=Scope.REQUEST,
    )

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

    analytics_writer = provide(AnalyticsProjectionWriter, scope=Scope.APP)

    @provide(scope=Scope.APP)
    def analytics_indices(self) -> AnalyticsIndices:
        return AnalyticsIndices(
            os.getenv("ELASTICSEARCH_ANALYTICS_PREFIX", "analytics")
        )

    @provide(scope=Scope.APP)
    async def activity_writer(
        self,
        adapter: ElasticsearchAdapter,
        indices: AnalyticsIndices,
        convertor: AnalyticsDocumentConvertor,
    ) -> ActivityTimelineProjectionWriter:
        writer = ElasticsearchActivityTimelineProjectionWriter(
            adapter,
            indices,
            convertor,
        )

        await writer.ensure_indices()

        return writer

    @provide(scope=Scope.APP)
    async def media_writer(
        self,
        adapter: ElasticsearchAdapter,
        indices: AnalyticsIndices,
        convertor: AnalyticsDocumentConvertor,
    ) -> MediaGalleryProjectionWriter:
        writer = ElasticsearchMediaGalleryProjectionWriter(
            adapter,
            indices,
            convertor,
        )

        await writer.ensure_indices()

        return writer

    @provide(scope=Scope.APP)
    async def reaction_writer(
        self,
        adapter: ElasticsearchAdapter,
        indices: AnalyticsIndices,
        convertor: AnalyticsDocumentConvertor,
    ) -> ReactionProjectionWriter:
        writer = ElasticsearchReactionProjectionWriter(
            adapter,
            indices,
            convertor,
        )

        await writer.ensure_indices()

        return writer

    @provide(scope=Scope.APP)
    async def voice_writer(
        self,
        adapter: ElasticsearchAdapter,
        indices: AnalyticsIndices,
        convertor: AnalyticsDocumentConvertor,
    ) -> VoiceActivityProjectionWriter:
        writer = ElasticsearchVoiceActivityProjectionWriter(
            adapter,
            indices,
            convertor,
        )

        await writer.ensure_indices()

        return writer

    @provide(scope=Scope.APP)
    async def stage_writer(
        self,
        adapter: ElasticsearchAdapter,
        indices: AnalyticsIndices,
        convertor: AnalyticsDocumentConvertor,
    ) -> StageInstanceProjectionWriter:
        writer = ElasticsearchStageInstanceProjectionWriter(
            adapter,
            indices,
            convertor,
        )

        await writer.ensure_indices()

        return writer

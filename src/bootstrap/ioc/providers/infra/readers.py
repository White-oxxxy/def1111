from dishka import Provider, Scope, provide

from src.application.ports.readers.activity_timeline.reader import (
    ActivityTimelineReader,
)
from src.application.ports.readers.media_gallery.reader import MediaGalleryReader
from src.application.ports.readers.message_feed.reader import MessageFeedReader
from src.application.ports.readers.reaction.reader import ReactionReader
from src.application.ports.readers.stage_instance.reader import StageInstanceReader
from src.application.ports.readers.statistics.reader import (
    EmojiTopReader,
    ParticipantRankingReader,
    StatisticsReader,
)
from src.application.ports.readers.voice_activity.reader import VoiceActivityReader
from src.infra.readers.activity import ElasticsearchActivityTimelineReader
from src.infra.readers.media import ElasticsearchMediaGalleryReader
from src.infra.readers.message import ElasticsearchMessageFeedReader
from src.infra.readers.reaction import ElasticsearchReactionReader
from src.infra.readers.stage import ElasticsearchStageInstanceReader
from src.infra.readers.statistics.aggregations import AnalyticsReports
from src.infra.readers.statistics.emoji import ElasticsearchEmojiTopReader
from src.infra.readers.statistics.ranking import ElasticsearchParticipantRankingReader
from src.infra.readers.statistics.summary import ElasticsearchStatisticsReader
from src.infra.readers.voice import ElasticsearchVoiceActivityReader


class ReadersProvider(Provider):
    message_feed = provide(
        ElasticsearchMessageFeedReader,
        provides=MessageFeedReader,
        scope=Scope.REQUEST,
    )

    activity_timeline = provide(
        ElasticsearchActivityTimelineReader,
        provides=ActivityTimelineReader,
        scope=Scope.REQUEST,
    )

    media_gallery = provide(
        ElasticsearchMediaGalleryReader,
        provides=MediaGalleryReader,
        scope=Scope.REQUEST,
    )

    reaction = provide(
        ElasticsearchReactionReader,
        provides=ReactionReader,
        scope=Scope.REQUEST,
    )

    voice_activity = provide(
        ElasticsearchVoiceActivityReader,
        provides=VoiceActivityReader,
        scope=Scope.REQUEST,
    )

    stage_instance = provide(
        ElasticsearchStageInstanceReader,
        provides=StageInstanceReader,
        scope=Scope.REQUEST,
    )

    reports = provide(AnalyticsReports, scope=Scope.REQUEST)
    ranking = provide(
        ElasticsearchParticipantRankingReader,
        provides=ParticipantRankingReader,
        scope=Scope.REQUEST,
    )
    emoji_top = provide(
        ElasticsearchEmojiTopReader,
        provides=EmojiTopReader,
        scope=Scope.REQUEST,
    )
    statistics = provide(
        ElasticsearchStatisticsReader,
        provides=StatisticsReader,
        scope=Scope.REQUEST,
    )

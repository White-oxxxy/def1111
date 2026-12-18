from dishka import Provider, Scope, provide

from src.application.projection.activity import ActivityEventConvertor
from src.application.projection.base import ProjectionHandler
from src.application.projection.coordinator import ProjectionCoordinator
from src.application.projection.message.convertor import MessageReadModelConvertor
from src.application.projection.message.gallery import MessageGalleryConvertor
from src.application.projection.message.handler import MessageProjectionHandler
from src.application.projection.message.policy import MessageVisibilityPolicy
from src.application.projection.message.validator import MessageProjectionValidator
from src.application.projection.reaction.convertor import ReactionEventConvertor
from src.application.projection.reaction.handler import ReactionProjectionHandler
from src.application.projection.stage.convertor import StageInstanceConvertor
from src.application.projection.stage.handler import StageProjectionHandler
from src.application.projection.stage.validator import StageProjectionValidator
from src.application.projection.voice.convertor import VoiceIntervalConvertor
from src.application.projection.voice.handler import VoiceProjectionHandler
from src.application.projection.voice.intervals import VoiceIntervalBuilder
from src.domain.event_store.base import AggregateType


class ProjectionHandlersProvider(Provider):
    activity_convertor = provide(ActivityEventConvertor, scope=Scope.APP)
    message_convertor = provide(MessageReadModelConvertor, scope=Scope.APP)
    gallery_convertor = provide(MessageGalleryConvertor, scope=Scope.APP)
    visibility = provide(MessageVisibilityPolicy, scope=Scope.APP)
    message_validator = provide(MessageProjectionValidator, scope=Scope.APP)
    reaction_convertor = provide(ReactionEventConvertor, scope=Scope.APP)
    voice_convertor = provide(VoiceIntervalConvertor, scope=Scope.APP)
    intervals = provide(VoiceIntervalBuilder, scope=Scope.APP)
    stage_convertor = provide(StageInstanceConvertor, scope=Scope.APP)
    stage_validator = provide(StageProjectionValidator, scope=Scope.APP)

    messages = provide(MessageProjectionHandler, scope=Scope.REQUEST)
    reactions = provide(ReactionProjectionHandler, scope=Scope.REQUEST)
    voice = provide(VoiceProjectionHandler, scope=Scope.REQUEST)
    stage = provide(StageProjectionHandler, scope=Scope.REQUEST)
    coordinator = provide(ProjectionCoordinator, scope=Scope.REQUEST)

    @provide(scope=Scope.REQUEST)
    def handlers(
        self,
        messages: MessageProjectionHandler,
        reactions: ReactionProjectionHandler,
        voice: VoiceProjectionHandler,
        stage: StageProjectionHandler,
    ) -> dict[AggregateType, ProjectionHandler]:
        return {
            AggregateType.MESSAGE: messages,
            AggregateType.REACTIONS: reactions,
            AggregateType.VOICE: voice,
            AggregateType.STAGE: stage,
        }

from dishka import Provider, Scope, provide

from src.application.projection.base import ProjectionHandler
from src.application.projection.coordinator import ProjectionCoordinator
from src.application.projection.message.handler import MessageProjectionHandler
from src.application.projection.reaction.handler import ReactionProjectionHandler
from src.application.projection.stage.handler import StageProjectionHandler
from src.application.projection.voice.handler import VoiceProjectionHandler
from src.domain.event_store.base import AggregateType


class ProjectionHandlersProvider(Provider):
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

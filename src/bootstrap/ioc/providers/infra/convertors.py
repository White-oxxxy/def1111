from dishka import Provider, Scope, provide

from src.infra.adapters.inbox_outbox.convertors.contracts import (
    IntegrationEventTypeMap,
    create_integration_event_type_map,
)
from src.infra.adapters.inbox_outbox.convertors.domain import (
    DomainEventIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.inbox import (
    IntegrationEventInboxMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.integration import (
    IntegrationEventMessageConvertor,
)
from src.infra.adapters.inbox_outbox.convertors.outbox.integration import (
    OutboxMessageIntegrationEventConvertor,
)
from src.infra.adapters.inbox_outbox.mappers import (
    InboxEventMapper,
    OutboxEventMapper,
)
from src.infra.adapters.inbox_outbox.validator import IntegrationEventValidator
from src.infra.adapters.observations.convertor import MessageObservationConvertor
from src.infra.adapters.observations.factory import MessageCommandFactory
from src.infra.adapters.observations.reaction_convertor import (
    ReactionObservationConvertor,
)
from src.infra.adapters.observations.reaction_factory import ReactionCommandFactory
from src.infra.adapters.observations.reaction_validator import (
    ReactionObservationValidator,
)
from src.infra.adapters.observations.stage_convertor import StageObservationConvertor
from src.infra.adapters.observations.stage_factory import StageCommandFactory
from src.infra.adapters.observations.stage_validator import StageObservationValidator
from src.infra.adapters.observations.validator import MessageObservationValidator
from src.infra.adapters.observations.voice_convertor import VoiceObservationConvertor
from src.infra.adapters.observations.voice_factory import VoiceCommandFactory
from src.infra.adapters.observations.voice_validator import VoiceObservationValidator
from src.infra.convertors.analytics import AnalyticsDocumentConvertor
from src.infra.convertors.message import MessageDocumentConvertor


class ConvertorsProvider(Provider):
    @provide(scope=Scope.APP)
    def event_type_map(self) -> IntegrationEventTypeMap:
        return create_integration_event_type_map()

    voice_observation = provide(VoiceObservationConvertor, scope=Scope.APP)
    voice_command_factory = provide(VoiceCommandFactory, scope=Scope.APP)
    voice_validator = provide(VoiceObservationValidator, scope=Scope.APP)
    stage_observation = provide(StageObservationConvertor, scope=Scope.APP)
    stage_command_factory = provide(StageCommandFactory, scope=Scope.APP)
    stage_validator = provide(StageObservationValidator, scope=Scope.APP)
    reaction_validator = provide(ReactionObservationValidator, scope=Scope.APP)
    reaction_command_factory = provide(ReactionCommandFactory, scope=Scope.APP)
    reaction_observation = provide(ReactionObservationConvertor, scope=Scope.APP)
    message_validator = provide(MessageObservationValidator, scope=Scope.APP)
    message_command_factory = provide(MessageCommandFactory, scope=Scope.APP)
    message_observation = provide(MessageObservationConvertor, scope=Scope.APP)
    analytics_document = provide(AnalyticsDocumentConvertor, scope=Scope.APP)
    message_document = provide(MessageDocumentConvertor, scope=Scope.APP)
    domain_event = provide(DomainEventIntegrationEventConvertor, scope=Scope.APP)
    integration_event_message = provide(
        IntegrationEventMessageConvertor,
        scope=Scope.APP,
    )
    integration_validator = provide(IntegrationEventValidator, scope=Scope.APP)
    inbox_convertor = provide(IntegrationEventInboxMessageConvertor, scope=Scope.APP)
    outbox_convertor = provide(OutboxMessageIntegrationEventConvertor, scope=Scope.APP)
    inbox_event_mapper = provide(InboxEventMapper, scope=Scope.APP)
    outbox_event_mapper = provide(OutboxEventMapper, scope=Scope.APP)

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
from src.infra.adapters.observations.validator import MessageObservationValidator
from src.infra.convertors.analytics import AnalyticsDocumentConvertor
from src.infra.convertors.message import MessageDocumentConvertor


class ConvertorsProvider(Provider):
    @provide(scope=Scope.APP)
    def event_type_map(self) -> IntegrationEventTypeMap:
        return create_integration_event_type_map()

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

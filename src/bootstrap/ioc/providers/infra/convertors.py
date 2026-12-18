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
from src.infra.convertors.analytics import AnalyticsDocumentConvertor
from src.infra.convertors.message import MessageDocumentConvertor


class ConvertorsProvider(Provider):
    @provide(scope=Scope.APP)
    def event_type_map(self) -> IntegrationEventTypeMap:
        return create_integration_event_type_map()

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

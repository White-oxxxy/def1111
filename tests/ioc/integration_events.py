from dishka import Provider, Scope, provide

from src.infra.adapters.inbox_outbox.convertors.contracts import IntegrationEventTypeMap


class EmptyEventTypeMapProvider(Provider):
    event_type_map = provide(
        IntegrationEventTypeMap,
        scope=Scope.APP,
        override=True,
    )
